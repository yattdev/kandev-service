package api

import (
	"bufio"
	"context"
	"crypto/tls"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/url"
	"strings"
	"sync/atomic"
	"testing"
	"time"
)

const canary = "SYNTHETIC-CREDENTIAL-NEVER-REPORT"

var original = actor{"task-fixture", "session-fixture", "workspace-fixture", "profile-fixture"}

func settings() exactSettings {
	return exactSettings{baseURL: "https://" + exactHost + "/api/v4/", accountPresent: true, authPresent: true}
}
func scope(context.Context) (actor, error) { return original, nil }
func bounded(t *testing.T) context.Context {
	t.Helper()
	ctx, cancel := context.WithTimeout(context.Background(), time.Second)
	t.Cleanup(cancel)
	return ctx
}
func request(ctx context.Context) *http.Request {
	r, _ := http.NewRequestWithContext(ctx, http.MethodGet, exactURL, nil)
	r.Header.Set("Private-Token", canary)
	return r
}

type fakeWire struct{ dials, requests atomic.Int32 }

func wire(t *testing.T, reply func(context.Context, *http.Request, net.Conn)) (*http.Transport, *fakeWire) {
	t.Helper()
	f := &fakeWire{}
	base := &http.Transport{DialTLSContext: func(ctx context.Context, _, _ string) (net.Conn, error) {
		f.dials.Add(1)
		a, b := net.Pipe() // No socket, DNS, TLS endpoint, proxy or real provider.
		t.Cleanup(func() { a.Close(); b.Close() })
		go func() {
			defer b.Close()
			b.SetDeadline(time.Now().Add(time.Second))
			r, err := http.ReadRequest(bufio.NewReader(b))
			if err == nil {
				f.requests.Add(1)
				reply(ctx, r, b)
			}
		}()
		return a, nil
	}}
	return base, f
}
func response(status int, header http.Header, body string) func(context.Context, *http.Request, net.Conn) {
	return func(_ context.Context, _ *http.Request, conn net.Conn) {
		r := &http.Response{StatusCode: status, ProtoMajor: 1, ProtoMinor: 1, Header: header,
			Body: io.NopCloser(strings.NewReader(body)), ContentLength: int64(len(body))}
		r.Write(conn)
	}
}
func client(t *testing.T, ctx context.Context, base *http.Transport) (*http.Client, *wireScope) {
	t.Helper()
	c, gate, err := newExactHTTP(ctx, base, original, scope, settings())
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(gate.base.CloseIdleConnections)
	return c, gate
}
func noSecret(t *testing.T, v any) {
	t.Helper()
	if strings.Contains(fmt.Sprint(v), canary) {
		t.Fatal("credential reached a report")
	}
}

func TestCuratedSuccessAndTransportPreservation(t *testing.T) {
	ctx := bounded(t)
	body := `{"name":"dev","commit":{"id":"` + strings.Repeat("a", 40) + `","author_email":"` + canary + `"},"token":"` + canary + `"}`
	base, f := wire(t, response(200, nil, body))
	base.TLSClientConfig = &tls.Config{MinVersion: tls.VersionTLS13}
	c, gate := client(t, ctx, base)
	if base.DisableKeepAlives || gate.base.TLSClientConfig == base.TLSClientConfig ||
		gate.base.TLSClientConfig.MinVersion != tls.VersionTLS13 || !gate.base.DisableKeepAlives ||
		gate.base.ForceAttemptHTTP2 || len(gate.base.TLSNextProto) != 0 || gate.base.MaxResponseHeaderBytes != headerLimit {
		t.Fatal("original transport changed or bounded clone lost settings")
	}
	resp, err := c.Do(request(ctx))
	if err != nil {
		t.Fatal(err)
	}
	result, err := exactResponse(resp)
	if err != nil {
		t.Fatal(err)
	}
	b, _ := json.Marshal(result)
	if result.Branch != "dev" || result.CommitID != strings.Repeat("a", 40) || f.requests.Load() != 1 {
		t.Fatal(result)
	}
	noSecret(t, string(b))
}

func TestRedirectsStopAfterOneRequest(t *testing.T) {
	for _, status := range []int{301, 302, 303, 307, 308} {
		for _, location := range []string{exactURL, "https://other.invalid/" + canary, "http://" + exactHost + "/"} {
			t.Run(fmt.Sprintf("%d/%s", status, strings.Split(location, ":")[0]), func(t *testing.T) {
				ctx := bounded(t)
				base, f := wire(t, response(status, http.Header{"Location": {location}}, canary))
				c, _ := client(t, ctx, base)
				resp, err := c.Do(request(ctx))
				if err != nil {
					t.Fatal(err)
				}
				result, err := exactResponse(resp)
				if err == nil || err.Error() != "REDIRECT_STOPPED" || f.requests.Load() != 1 || result.CommitID != "" {
					t.Fatal("redirect followed")
				}
				noSecret(t, err)
				noSecret(t, result)
			})
		}
	}
}

func TestWrongScopeRejectedAtCreationAndBeforeWire(t *testing.T) {
	for _, field := range []string{"task", "session", "workspace", "profile"} {
		t.Run(field, func(t *testing.T) {
			ctx := bounded(t)
			base, f := wire(t, response(200, nil, ""))
			changed := original
			switch field {
			case "task":
				changed.task = "wrong"
			case "session":
				changed.session = "wrong"
			case "workspace":
				changed.workspace = "wrong"
			case "profile":
				changed.profile = "wrong"
			}
			bad := func(context.Context) (actor, error) { return changed, nil }
			if _, _, err := newExactHTTP(ctx, base, original, bad, settings()); err == nil {
				t.Fatal("wrong binding accepted")
			}
			c, gate := client(t, ctx, base)
			gate.current = bad
			_, err := c.Do(request(ctx))
			if err == nil || f.dials.Load() != 0 {
				t.Fatal("revoked binding reached wire")
			}
		})
	}
	ctx := bounded(t)
	base, _ := wire(t, response(200, nil, ""))
	_, _, err := newExactHTTP(ctx, base, original, func(context.Context) (actor, error) { return actor{}, errors.New(canary) }, settings())
	if err == nil {
		t.Fatal("binding source failure accepted")
	}
	noSecret(t, err)
}

func TestWrongRequestAndSecretHeadersDeniedWithoutWire(t *testing.T) {
	cases := map[string]func(*http.Request){
		"http":          func(r *http.Request) { r.URL.Scheme = "http" },
		"host":          func(r *http.Request) { r.URL.Host = "other.invalid" },
		"port":          func(r *http.Request) { r.URL.Host = exactHost + ":443" },
		"project":       func(r *http.Request) { r.URL.Path = strings.ReplaceAll(r.URL.Path, "1635", "1636") },
		"branch":        func(r *http.Request) { r.URL.Path = strings.ReplaceAll(r.URL.Path, "dev", "main") },
		"encoded":       func(r *http.Request) { r.URL.RawPath = strings.ReplaceAll(r.URL.Path, "dev", "%64ev") },
		"query":         func(r *http.Request) { r.URL.RawQuery = "token=" + canary },
		"fragment":      func(r *http.Request) { r.URL.Fragment = canary },
		"host_header":   func(r *http.Request) { r.Host = "other.invalid" },
		"post":          func(r *http.Request) { r.Method = "POST" },
		"body":          func(r *http.Request) { r.Body = io.NopCloser(strings.NewReader(canary)) },
		"extra_header":  func(r *http.Request) { r.Header.Set("X-Secret", canary) },
		"missing_auth":  func(r *http.Request) { r.Header.Del("Private-Token") },
		"multiple_auth": func(r *http.Request) { r.Header.Set("Authorization", canary) },
		"huge_auth":     func(r *http.Request) { r.Header.Set("Private-Token", strings.Repeat("a", headerLimit+1)) },
	}
	for name, mutate := range cases {
		t.Run(name, func(t *testing.T) {
			ctx := bounded(t)
			base, f := wire(t, response(200, nil, ""))
			c, _ := client(t, ctx, base)
			r := request(ctx)
			mutate(r)
			_, err := c.Do(r)
			if err == nil || f.dials.Load() != 0 {
				t.Fatal("invalid request reached wire")
			}
			// net/http may include a supplied URL in its outer url.Error. The native
			// command must publish constant categories, never that outer error.
			noSecret(t, exactFailure(err))
		})
	}
}

func TestUnsafeOptionsMissingAuthAndDeadlineDenied(t *testing.T) {
	for _, name := range []string{"account", "auth", "base", "debug", "headers", "include", "paginate", "tls"} {
		t.Run(name, func(t *testing.T) {
			ctx := bounded(t)
			base, f := wire(t, response(200, nil, ""))
			cfg := settings()
			switch name {
			case "account":
				cfg.accountPresent = false
			case "auth":
				cfg.authPresent = false
			case "base":
				cfg.baseURL = "https://other.invalid/api/v4/"
			case "debug":
				cfg.debug = true
			case "headers":
				cfg.customHeaders = true
			case "include":
				cfg.outputHeaders = true
			case "paginate":
				cfg.paginate = true
			case "tls":
				base.TLSClientConfig = &tls.Config{InsecureSkipVerify: true}
			}
			if _, _, err := newExactHTTP(ctx, base, original, scope, cfg); err == nil || f.dials.Load() != 0 {
				t.Fatal("unsafe options accepted")
			}
		})
	}
	base, _ := wire(t, response(200, nil, ""))
	if _, _, err := newExactHTTP(context.Background(), base, original, scope, settings()); err == nil {
		t.Fatal("unbounded operation")
	}
	if _, _, err := newExactHTTP(bounded(t), base, original, nil, settings()); err == nil {
		t.Fatal("missing authenticated adapter")
	}
}

func TestNoRetryOrSecondSubmission(t *testing.T) {
	for _, status := range []int{429, 500, 503} {
		t.Run(fmt.Sprint(status), func(t *testing.T) {
			ctx := bounded(t)
			base, f := wire(t, response(status, http.Header{"Retry-After": {"0"}}, canary))
			c, _ := client(t, ctx, base)
			resp, err := c.Do(request(ctx))
			if err != nil {
				t.Fatal(err)
			}
			result, err := exactResponse(resp)
			if err == nil || result.Status != status || f.requests.Load() != 1 {
				t.Fatal("status retried")
			}
			_, err = c.Do(request(ctx))
			if err == nil || f.requests.Load() != 1 {
				t.Fatal("second attempt reached provider")
			}
			noSecret(t, err)
		})
	}
	ctx := bounded(t)
	base, f := wire(t, func(context.Context, *http.Request, net.Conn) {})
	c, _ := client(t, ctx, base)
	_, err := c.Do(request(ctx))
	if err == nil || f.dials.Load() != 1 || f.requests.Load() != 1 {
		t.Fatal("connection failure retried")
	}
	noSecret(t, err)
}

func TestProxyIsNotBypassed(t *testing.T) {
	ctx := bounded(t)
	base, f := wire(t, response(200, nil, ""))
	base.Proxy = http.ProxyURL(&url.URL{Scheme: "http", Host: "proxy.invalid"})
	c, _ := client(t, ctx, base)
	_, err := c.Do(request(ctx))
	if err == nil || f.dials.Load() != 0 {
		t.Fatal("unqualified proxy used or bypassed")
	}
}

func TestResponseOverflowHeaderRejectionAndSchema(t *testing.T) {
	cases := map[string]struct {
		header http.Header
		body   string
	}{
		"overflow":        {nil, strings.Repeat("a", bodyLimit+1)},
		"secret_header":   {http.Header{"Set-Cookie": {canary}}, "{}"},
		"header_overflow": {http.Header{"X-Huge": {strings.Repeat("a", headerLimit+1)}}, "{}"},
		"malformed":       {nil, canary},
		"wrong_branch":    {nil, `{"name":"main","commit":{"id":"` + strings.Repeat("a", 40) + `"}}`},
		"bad_commit":      {nil, `{"name":"dev","commit":{"id":"` + canary + `"}}`},
	}
	for name, tc := range cases {
		t.Run(name, func(t *testing.T) {
			ctx := bounded(t)
			base, f := wire(t, response(200, tc.header, tc.body))
			c, _ := client(t, ctx, base)
			resp, err := c.Do(request(ctx))
			if err != nil {
				if name != "header_overflow" {
					t.Fatal(err)
				}
				noSecret(t, err)
				return
			}
			result, err := exactResponse(resp)
			if err == nil || result.CommitID != "" || f.requests.Load() != 1 {
				t.Fatal("unqualified response accepted")
			}
			noSecret(t, err)
			noSecret(t, result)
		})
	}
	resp := &http.Response{StatusCode: 200, ContentLength: -1, Body: io.NopCloser(strings.NewReader(strings.Repeat("a", bodyLimit+1)))}
	if _, err := exactResponse(resp); err == nil || err.Error() != "RESPONSE_OVERFLOW" {
		t.Fatal("unknown length bypassed limit")
	}
}

func TestCancellationAndStalledHeadersOrBody(t *testing.T) {
	for _, phase := range []string{"pre_cancel", "headers", "body"} {
		t.Run(phase, func(t *testing.T) {
			ctx, cancel := context.WithTimeout(context.Background(), 30*time.Millisecond)
			defer cancel()
			base, f := wire(t, func(ctx context.Context, _ *http.Request, conn net.Conn) {
				if phase == "body" {
					io.WriteString(conn, "HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\n")
				}
				<-ctx.Done()
			})
			c, _ := client(t, ctx, base)
			if phase == "pre_cancel" {
				cancel()
			}
			start := time.Now()
			resp, err := c.Do(request(ctx))
			if err == nil {
				_, err = exactResponse(resp)
			}
			if err == nil || time.Since(start) > time.Second {
				t.Fatal("deadline was not enforced")
			}
			if phase == "pre_cancel" && f.dials.Load() != 0 {
				t.Fatal("cancelled request reached wire")
			}
			noSecret(t, err)
		})
	}
}

func TestSecretErrorsOnlyProduceConstantCategories(t *testing.T) {
	for _, err := range []error{errors.New(canary), &url.Error{Op: "Get", URL: exactURL + "?token=" + canary, Err: errors.New(canary)}} {
		if got := exactFailure(err); got != "EXACT_READ_STOPPED" {
			t.Fatal("private error was reported")
		}
	}
}
