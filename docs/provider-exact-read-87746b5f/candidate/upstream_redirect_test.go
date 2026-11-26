// Extracted verbatim from glab 9b430a11f95ec78d87f19be071d1c381d8803630 internal/api/redirect.go.
// Native GET policy characterization only. Non-GET hint dependencies are inert stubs.
package api

import (
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strings"
	"testing"
)

func refuseMethodChangingRedirect(req *http.Request, via []*http.Request) error {
	// Setting CheckRedirect replaces the default policy, loop limit included.
	if len(via) >= 10 {
		return errors.New("stopped after 10 redirects")
	}

	original := via[0]
	if req.Method == original.Method {
		return nil
	}

	err := fmt.Errorf("refusing to follow the %d redirect from %s, which would resend this %s request as a %s without its body",
		req.Response.StatusCode, via[len(via)-1].URL.Redacted(), original.Method, req.Method)
	if original.URL.Scheme == "http" && req.URL.Scheme == "https" && original.URL.Hostname() == req.URL.Hostname() && httpsPort(original.URL) == httpsPort(req.URL) {
		return fmt.Errorf("%w; the server redirects http to https, %s", err, apiProtocolHint(original.URL.Host))
	}
	return err
}
func httpsPort(u *url.URL) string {
	if u.Port() != "" {
		return u.Port()
	}
	return "443"
}
func apiProtocolHint(string) string { return "NOT_EXERCISED_BY_GET_TEST" }

type inMemoryProvider func(*http.Request) (*http.Response, error)

func (f inMemoryProvider) RoundTrip(r *http.Request) (*http.Response, error) { return f(r) }
func TestPinnedUpstreamGETFollowsSameAndCrossOriginRedirect(t *testing.T) {
	for _, location := range []string{exactURL, "https://other.invalid/"} {
		t.Run(location, func(t *testing.T) {
			calls := 0
			c := &http.Client{CheckRedirect: refuseMethodChangingRedirect, Transport: inMemoryProvider(func(r *http.Request) (*http.Response, error) {
				calls++
				status := 200
				h := http.Header{}
				if calls == 1 {
					status = 302
					h.Set("Location", location)
				}
				return &http.Response{StatusCode: status, Header: h, Body: io.NopCloser(strings.NewReader("{}")), Request: r}, nil
			})}
			req, _ := http.NewRequest("GET", exactURL, nil)
			resp, err := c.Do(req)
			if err != nil {
				t.Fatal(err)
			}
			resp.Body.Close()
			if calls != 2 {
				t.Fatal("pinned GET policy did not follow redirect")
			}
		})
	}
}
