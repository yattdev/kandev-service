package api

import (
	"context"
	"errors"
	"fixture/dbg"
	"fixture/gitlab"
	"fixture/oauth2"
	"net/http"
	"net/url"
	"strings"
	"testing"
	"time"
)

const host = "gitlab.savoirfairelinux.com"
const canary = "SYNTHETIC-RESOLVER-ONLY-NEVER-A-REAL-CREDENTIAL"

type cfg struct {
	values, source map[string]string
	fail           map[string]error
	reads          []string
	headers        int
	keyring        bool
}

func configuration() *cfg {
	return &cfg{values: map[string]string{}, source: map[string]string{}, fail: map[string]error{}}
}
func (c *cfg) Get(h, k string) (string, error) { v, _, e := c.GetWithSource(h, k, true); return v, e }
func (c *cfg) GetWithSource(h, k string, search bool) (string, string, error) {
	c.reads = append(c.reads, k)
	if h != host {
		panic("unexpected synthetic host")
	}
	if !search && (c.source[k] == "GITLAB_TOKEN" || c.source[k] == "GITLAB_ACCESS_TOKEN" || c.source[k] == "GLAB_IS_OAUTH2") {
		return "", "", nil
	}
	return c.values[k], c.source[k], c.fail[k]
}
func (c *cfg) FixtureProxy() (*url.URL, error)            { return nil, c.fail["proxy"] }
func (c *cfg) FixtureHeaders() (map[string]string, error) { c.headers++; return nil, c.fail["headers"] }
func (c *cfg) FixtureKeyring() bool                       { return c.keyring }
func reset()                                              { gitlab.HeaderCalls = 0; oauth2.Constructors = 0; oauth2.HeaderCalls = 0; dbg.Logs = nil }
func built(t *testing.T, c *cfg, opts ...FromConfigOption) *Client {
	t.Helper()
	v, e := NewClientFromConfig(host, c, false, "synthetic-glab", opts...)
	if e != nil {
		t.Fatal("synthetic resolver failed")
	}
	return v
}

func TestPinnedResolverSelection(t *testing.T) {
	for _, tc := range []struct {
		name, source  string
		oauth         bool
		explicitOAuth bool
		job           bool
		want          string
	}{
		{"envPATOverridesStoredOAuth", "GITLAB_TOKEN", true, false, true, "PAT"},
		{"accessEnvPATOverridesStoredOAuth", "GITLAB_ACCESS_TOKEN", true, false, false, "PAT"},
		{"explicitEnvOAuthPreserved", "GITLAB_TOKEN", true, true, true, "OAUTH_ACCESS"},
		{"storedPATPreferredToCIJob", "config-file", false, false, true, "PAT"},
		{"keyringPAT", "keyring", false, false, false, "PAT"},
		{"storedOAuthAccessOnly", "config-file", true, false, true, "OAUTH_ACCESS"},
		{"CIJobOnly", "", false, false, true, "JOB"},
		{"missingSourcePublicFallback", "", false, false, false, "UNAUTHENTICATED"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			reset()
			c := configuration()
			if tc.source != "" {
				c.values["token"] = canary
				c.source["token"] = tc.source
			}
			if tc.oauth {
				c.values["is_oauth2"] = "true"
			}
			if tc.explicitOAuth {
				c.source["is_oauth2"] = "GLAB_IS_OAUTH2"
			}
			if tc.job {
				c.values["job_token"] = canary
			}
			v := built(t, c)
			got := ""
			switch v.authSource.(type) {
			case gitlab.AccessTokenAuthSource:
				got = "PAT"
			case gitlab.JobTokenAuthSource:
				got = "JOB"
			case oauth2AccessTokenOnlyAuthSource:
				got = "OAUTH_ACCESS"
			case gitlab.Unauthenticated:
				got = "UNAUTHENTICATED"
			}
			if got != tc.want {
				t.Fatalf("auth kind %q, expected %q", got, tc.want)
			}
			if gitlab.HeaderCalls != 0 || oauth2.HeaderCalls != 0 {
				t.Fatal("header used while selecting source")
			}
		})
	}
}

func TestPinnedResolverErrorsAndOAuthFallback(t *testing.T) {
	for _, key := range []string{"token", "job_token", "proxy", "headers"} {
		t.Run(key, func(t *testing.T) {
			reset()
			c := configuration()
			c.values["token"] = canary
			c.fail[key] = errors.New(canary)
			if _, e := NewClientFromConfig(host, c, false, "synthetic"); e == nil {
				t.Fatal("dependency error hidden")
			}
			if gitlab.HeaderCalls != 0 {
				t.Fatal("error triggered Header")
			}
		})
	}
	t.Run("keyringMissingDoesNotFallback", func(t *testing.T) {
		reset()
		c := configuration()
		c.keyring = true
		if _, e := NewClientFromConfig(host, c, false, "synthetic"); e == nil {
			t.Fatal("missing keyring source allowed")
		}
	})
	t.Run("OAuthMissingAllDoesNotFallback", func(t *testing.T) {
		reset()
		c := configuration()
		c.values["is_oauth2"] = "true"
		if _, e := NewClientFromConfig(host, c, false, "synthetic"); e == nil {
			t.Fatal("missing OAuth allowed")
		}
	})
	t.Run("refreshReadErrorWithAccessTokenLogsRawError", func(t *testing.T) {
		reset()
		c := configuration()
		c.values["token"] = canary
		c.values["is_oauth2"] = "true"
		c.fail["oauth2_refresh_token"] = errors.New(canary)
		v := built(t, c)
		if _, ok := v.authSource.(oauth2AccessTokenOnlyAuthSource); !ok {
			t.Fatal("native fallback changed")
		}
		if !strings.Contains(strings.Join(dbg.Logs, ""), canary) {
			t.Fatal("expected raw-debug-error gap characterization")
		}
	})
	t.Run("refreshSourceConstructedBeforeAnyHeader", func(t *testing.T) {
		reset()
		c := configuration()
		c.values["token"] = canary
		c.values["is_oauth2"] = "true"
		c.values["oauth2_refresh_token"] = canary
		v := built(t, c)
		if _, ok := v.authSource.(gitlab.OAuthTokenSource); !ok || oauth2.Constructors != 1 || gitlab.HeaderCalls != 0 {
			t.Fatal("native OAuth construction path changed")
		}
	})
}

func TestPinnedResolverIsNotAPresenceOperation(t *testing.T) {
	reset()
	c := configuration()
	c.values["token"] = canary
	v := built(t, c)
	if c.headers != 1 || !contains(c.reads, "token") || !contains(c.reads, "job_token") {
		t.Fatal("expected secret/header-resolution characterization")
	}
	if contains(c.reads, "user") || contains(c.reads, "account") {
		t.Fatal("native resolver unexpectedly became an account-presence check")
	}
	u, _ := url.Parse("https://" + host + "/api/v4/projects/1635/repository/branches/dev")
	r, e := NewHTTPRequest(context.Background(), v, http.MethodGet, u, nil, nil, false)
	if e != nil || r.Header.Get("PRIVATE-TOKEN") != canary || gitlab.HeaderCalls != 1 {
		t.Fatal("native header application changed")
	}
	// No HTTP is sent by any dependency double in this suite.
}
func contains(v []string, s string) bool {
	for _, x := range v {
		if x == s {
			return true
		}
	}
	return false
}

func TestPinnedPublicFallbackBuildsRequestWithoutAuth(t *testing.T) {
	reset()
	v := built(t, configuration())
	u, _ := url.Parse("https://" + host + "/api/v4/projects/1635/repository/branches/dev")
	r, e := NewHTTPRequest(context.Background(), v, http.MethodGet, u, nil, nil, false)
	if e != nil || len(r.Header) != 1 || r.Header.Get("User-Agent") != "synthetic-glab" || gitlab.HeaderCalls != 0 {
		t.Fatal("native public fallback characterization changed")
	}
}

func TestPinnedStoredExpiryAndOriginalOption(t *testing.T) {
	for _, source := range []string{"config-file", "keyring", "GITLAB_TOKEN"} {
		t.Run(source, func(t *testing.T) {
			reset()
			c := configuration()
			c.source["token"] = source
			c.source["is_oauth2"] = "GLAB_IS_OAUTH2"
			c.values["token"] = canary
			c.values["is_oauth2"] = "true"
			c.values["oauth2_expiry_date"] = time.Now().Add(-time.Hour).UTC().Format(time.RFC3339)
			v := built(t, c)
			a, ok := v.authSource.(oauth2AccessTokenOnlyAuthSource)
			if !ok || a.expiry.IsZero() != (source == "GITLAB_TOKEN") {
				t.Fatal("native expiry selection changed")
			}
		})
	}
	t.Run("WithoutEnvOptionNotAnApprovedOwnerWorkaround", func(t *testing.T) {
		reset()
		c := configuration()
		c.source["token"] = "GITLAB_TOKEN"
		c.values["token"] = canary
		c.values["job_token"] = canary
		v := built(t, c, func(o *fromConfigOptions) { o.searchEnvForIdentity = false })
		if _, ok := v.authSource.(gitlab.JobTokenAuthSource); !ok {
			t.Fatal("native opt-out characterization changed")
		}
	})
}
