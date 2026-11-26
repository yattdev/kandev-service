package api

import (
	"fmt"
	"net/http"
	"testing"
)

type retryFixture func(*http.Request) (*http.Response, error)

func (f retryFixture) RoundTrip(r *http.Request) (*http.Response, error) { return f(r) }

func TestLateRedirectPolicyOverrideCannotSendAnotherRequest(t *testing.T) {
	ctx := bounded(t)
	base, f := wire(t, response(302, http.Header{"Location": {"https://other.invalid/?token=" + canary}}, ""))
	c, _ := client(t, ctx, base)
	c.CheckRedirect = nil // Simulate a later native-client policy overwrite.
	_, err := c.Do(request(ctx))
	if err == nil || f.requests.Load() != 1 || f.dials.Load() != 1 {
		t.Fatal("late redirect policy bypassed the one-attempt gate")
	}
	noSecret(t, exactFailure(err))
}

func TestHiddenRetryWrapperCannotSendAnotherRequest(t *testing.T) {
	for _, status := range []int{429, 500, 503} {
		t.Run(fmt.Sprint(status), func(t *testing.T) {
			ctx := bounded(t)
			base, f := wire(t, response(status, nil, ""))
			c, gate := client(t, ctx, base)
			c.Transport = retryFixture(func(r *http.Request) (*http.Response, error) {
				resp, err := gate.RoundTrip(r)
				if err != nil {
					return resp, err
				}
				resp.Body.Close()
				return gate.RoundTrip(r.Clone(r.Context()))
			})
			_, err := c.Do(request(ctx))
			if err == nil || f.requests.Load() != 1 || f.dials.Load() != 1 {
				t.Fatal("hidden retry bypassed the one-attempt gate")
			}
			noSecret(t, exactFailure(err))
		})
	}
}

func TestRefreshAttemptStopsBeforeAnyProviderRequest(t *testing.T) {
	ctx := bounded(t)
	base, f := wire(t, response(200, nil, ""))
	c, _ := client(t, ctx, base)
	r := request(ctx)
	r.Method = "POST"
	r.URL.Path = "/oauth/token"
	if _, err := c.Do(r); err == nil {
		t.Fatal("refresh admitted")
	}
	if _, err := c.Do(request(ctx)); err == nil {
		t.Fatal("request attempted after refresh failure")
	}
	if f.requests.Load() != 0 || f.dials.Load() != 0 {
		t.Fatal("refresh traffic reached provider")
	}
}

func TestSeparateStartupClientIsOutsidePerClientBudgetCharacterization(t *testing.T) {
	// This is a gap characterization, NOT a passing whole-process invariant.
	// Native startup/finalizers must be separately excluded by the command owner.
	ctx := bounded(t)
	base, f := wire(t, response(200, nil, "{}"))
	c, _ := client(t, ctx, base)
	resp, err := c.Do(request(ctx))
	if err != nil {
		t.Fatal(err)
	}
	resp.Body.Close()
	auxiliary := &http.Client{Transport: base}
	r, _ := http.NewRequestWithContext(ctx, "GET", "https://updates.invalid/version", nil)
	resp, err = auxiliary.Do(r) // No auth header or real network; private net.Pipe.
	if err != nil {
		t.Fatal(err)
	}
	resp.Body.Close()
	base.CloseIdleConnections()
	if f.requests.Load() != 2 {
		t.Fatal("expected exact-client + independent auxiliary client")
	}
}
