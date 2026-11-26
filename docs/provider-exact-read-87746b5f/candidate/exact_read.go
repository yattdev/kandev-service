// Source-only native glab API transport candidate. No CLI, auth resolver,
// task wrapper, installed integration or authority producer is supplied here.
package api

import (
	"context"
	"crypto/tls"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/url"
	"regexp"
	"strings"
	"sync/atomic"
	"time"
)

const exactURL = "https://gitlab.savoirfairelinux.com/api/v4/projects/1635/repository/branches/dev"
const exactHost = "gitlab.savoirfairelinux.com"
const bodyLimit = 64 * 1024
const headerLimit = 16 * 1024
const deadline = 10 * time.Second

// These values MUST come from an authenticated existing caller binding, never
// command arguments or caller-supplied environment. That adapter is NOT included.
type actor struct{ task, session, workspace, profile string }
type exactSettings struct {
	baseURL                                       string
	accountPresent, authPresent                   bool
	debug, customHeaders, outputHeaders, paginate bool
}

// wireScope is an in-process invariant gate, not an authentication mechanism.
// A native glab integration must use the original AuthSource/transport builder.
type wireScope struct {
	base     *http.Transport
	current  func(context.Context) (actor, error)
	expected actor
	until    time.Time
	used     atomic.Bool
}

func newExactHTTP(ctx context.Context, base *http.Transport, expected actor, current func(context.Context) (actor, error), cfg exactSettings) (*http.Client, *wireScope, error) {
	if base == nil || current == nil || expected.task == "" || expected.session == "" || expected.workspace == "" || expected.profile == "" {
		return nil, nil, errors.New("BINDING_UNAVAILABLE")
	}
	until, bounded := ctx.Deadline()
	if !bounded || time.Until(until) > deadline || ctx.Err() != nil {
		return nil, nil, errors.New("DEADLINE_REQUIRED")
	}
	a, err := current(ctx)
	if err != nil || a != expected {
		return nil, nil, errors.New("CALLER_DENIED")
	}
	if !cfg.accountPresent || !cfg.authPresent {
		return nil, nil, errors.New("LOCAL_AUTH_UNQUALIFIED")
	}
	if cfg.baseURL != "https://"+exactHost+"/api/v4/" || cfg.debug || cfg.customHeaders || cfg.outputHeaders || cfg.paginate {
		return nil, nil, errors.New("OPTIONS_UNQUALIFIED")
	}
	if base.TLSClientConfig != nil && base.TLSClientConfig.InsecureSkipVerify {
		return nil, nil, errors.New("TLS_UNQUALIFIED")
	}
	// Preserve original TLS/CA/cert/dial/proxy settings. Do not accept an arbitrary
	// RoundTripper whose internal retry/debug/auth behavior cannot be established.
	t := base.Clone()
	t.DisableKeepAlives = true
	t.ForceAttemptHTTP2 = false
	t.TLSNextProto = map[string]func(string, *tls.Conn) http.RoundTripper{}
	if t.TLSClientConfig == nil {
		t.TLSClientConfig = &tls.Config{MinVersion: tls.VersionTLS12}
	}
	t.TLSClientConfig.NextProtos = []string{"http/1.1"}
	t.MaxResponseHeaderBytes = headerLimit
	t.ResponseHeaderTimeout = deadline
	t.TLSHandshakeTimeout = deadline
	s := &wireScope{base: t, expected: expected, current: current, until: until}
	c := &http.Client{Transport: s, Timeout: deadline, CheckRedirect: func(*http.Request, []*http.Request) error {
		return http.ErrUseLastResponse
	}}
	return c, s, nil
}

func (s *wireScope) RoundTrip(r *http.Request) (*http.Response, error) {
	if !s.used.CompareAndSwap(false, true) {
		return nil, errors.New("ATTEMPT_ALREADY_CONSUMED")
	}
	if r.Context().Err() != nil {
		return nil, errors.New("CANCELLED")
	}
	requestDeadline, bounded := r.Context().Deadline()
	if !bounded || requestDeadline.After(s.until) {
		return nil, errors.New("DEADLINE_REQUIRED")
	}
	a, err := s.current(r.Context())
	if err != nil || a != s.expected {
		return nil, errors.New("CALLER_DENIED")
	}
	if r.URL == nil || r.URL.String() != exactURL || (r.Host != "" && r.Host != exactHost) || r.Method != http.MethodGet ||
		(r.Body != nil && r.Body != http.NoBody) || r.ContentLength != 0 || len(r.TransferEncoding) != 0 {
		return nil, errors.New("REQUEST_DENIED")
	}
	credentials, size := 0, 0
	for key, values := range r.Header {
		switch strings.ToLower(key) {
		case "authorization", "private-token", "job-token":
			if len(values) != 1 || values[0] == "" {
				return nil, errors.New("AUTH_HEADER_UNQUALIFIED")
			}
			credentials++
		case "accept", "user-agent":
		default:
			return nil, errors.New("HEADER_DENIED")
		}
		for _, value := range values {
			size += len(key) + len(value)
		}
	}
	if credentials != 1 || size > headerLimit {
		return nil, errors.New("AUTH_HEADER_UNQUALIFIED")
	}
	if s.base.Proxy != nil {
		proxy, err := s.base.Proxy(r)
		if err != nil || proxy != nil {
			// Do not silently bypass an operator proxy or send CONNECT/auth traffic.
			return nil, errors.New("PROXY_UNQUALIFIED")
		}
	}
	resp, err := s.base.RoundTrip(r)
	if err != nil {
		if r.Context().Err() != nil {
			return nil, errors.New("CANCELLED_OR_DEADLINE")
		}
		return nil, errors.New("TRANSPORT_UNQUALIFIED")
	}
	return resp, nil
}

type exactReceipt struct {
	Status   int    `json:"status"`
	Branch   string `json:"branch,omitempty"`
	CommitID string `json:"commit_id,omitempty"`
}

var commitID = regexp.MustCompile(`^(?:[0-9a-f]{40}|[0-9a-f]{64})$`)

// The command integration must use this category, never a raw net/http error:
// url.Error embeds the supplied URL, and lower layers can contain private text.
func exactFailure(err error) string {
	var outer *url.Error
	if errors.As(err, &outer) {
		err = outer.Err
	}
	if err == nil {
		return ""
	}
	switch err.Error() {
	case "BINDING_UNAVAILABLE", "CALLER_DENIED", "DEADLINE_REQUIRED", "CANCELLED",
		"LOCAL_AUTH_UNQUALIFIED", "OPTIONS_UNQUALIFIED", "TLS_UNQUALIFIED", "PROXY_UNQUALIFIED",
		"ATTEMPT_ALREADY_CONSUMED", "REQUEST_DENIED", "HEADER_DENIED", "AUTH_HEADER_UNQUALIFIED",
		"CANCELLED_OR_DEADLINE", "TRANSPORT_UNQUALIFIED", "RESPONSE_UNQUALIFIED",
		"RESPONSE_HEADER_DENIED", "REDIRECT_STOPPED", "HTTP_STATUS_STOPPED", "RESPONSE_OVERFLOW",
		"RESPONSE_READ_STOPPED", "RESPONSE_SCHEMA_DENIED":
		return err.Error()
	default:
		return "EXACT_READ_STOPPED"
	}
}

// Buffer within a strict bound before exposing a curated result. No provider
// headers, error bodies, author data or credential-bearing details are returned.
func exactResponse(resp *http.Response) (exactReceipt, error) {
	if resp == nil || resp.Body == nil {
		return exactReceipt{}, errors.New("RESPONSE_UNQUALIFIED")
	}
	defer resp.Body.Close()
	result := exactReceipt{Status: resp.StatusCode}
	for key := range resp.Header {
		lower := strings.ToLower(key)
		if strings.Contains(lower, "token") || strings.Contains(lower, "authorization") || strings.Contains(lower, "cookie") {
			return result, errors.New("RESPONSE_HEADER_DENIED")
		}
	}
	if resp.StatusCode >= 300 && resp.StatusCode < 400 {
		return result, errors.New("REDIRECT_STOPPED")
	}
	if resp.StatusCode != 200 {
		return result, errors.New("HTTP_STATUS_STOPPED")
	}
	if resp.ContentLength > bodyLimit {
		return result, errors.New("RESPONSE_OVERFLOW")
	}
	body, err := io.ReadAll(io.LimitReader(resp.Body, bodyLimit+1))
	if len(body) > bodyLimit {
		return result, errors.New("RESPONSE_OVERFLOW")
	}
	if err != nil {
		return result, errors.New("RESPONSE_READ_STOPPED")
	}
	var branch struct {
		Name   string `json:"name"`
		Commit struct {
			ID string `json:"id"`
		} `json:"commit"`
	}
	if json.Unmarshal(body, &branch) != nil || branch.Name != "dev" || !commitID.MatchString(branch.Commit.ID) {
		return result, errors.New("RESPONSE_SCHEMA_DENIED")
	}
	result.Branch, result.CommitID = branch.Name, branch.Commit.ID
	return result, nil
}
