// Native resolver dependencies, all synthetic. No HTTP sends or real SDK.
package api

import (
	"context"
	"errors"
	"fixture/gitlab"
	"net/http"
	"net/url"
	"time"
)

type TransportCache struct{}
type fromConfigOptions struct {
	searchEnvForIdentity, withoutAuthentication bool
	transports                                  *TransportCache
}
type FromConfigOption func(*fromConfigOptions)
type ClientOption func(*Client) error
type newAuthSource func(*http.Client) (gitlab.AuthSource, error)
type Client struct {
	transports *TransportCache
	authSource gitlab.AuthSource
	httpClient *http.Client
	baseURL    string
	userAgent  string
	proxy      *url.URL
	headers    map[string]string
	insecure   bool
}
type unauthenticatedError struct{ error }
type fixtureLab struct{ UserAgent string }

func (c *Client) Lab() *fixtureLab { return &fixtureLab{c.userAgent} }
func NewClient(auth newAuthSource, opts ...ClientOption) (*Client, error) {
	c := &Client{httpClient: &http.Client{}}
	for _, o := range opts {
		if err := o(c); err != nil {
			return nil, err
		}
	}
	a, err := auth(c.httpClient)
	c.authSource = a
	return c, err
}
func WithUserAgent(v string) ClientOption {
	return func(c *Client) error { c.userAgent = v; return nil }
}
func WithProxy(v *url.URL) ClientOption { return func(c *Client) error { c.proxy = v; return nil } }
func WithCustomHeaders(v map[string]string, _ ...string) ClientOption {
	return func(c *Client) error { c.headers = v; return nil }
}
func WithBaseURL(v string) ClientOption { return func(c *Client) error { c.baseURL = v; return nil } }
func WithCustomCA(string) ClientOption  { return func(*Client) error { return nil } }
func WithClientCertificate(string, string, func() (string, error)) ClientOption {
	return func(*Client) error { return nil }
}
func WithInsecureSkipVerify(v bool) ClientOption {
	return func(c *Client) error { c.insecure = v; return nil }
}

type oauth2AccessTokenOnlyAuthSource struct {
	token, host string
	expiry      time.Time
}

func (a oauth2AccessTokenOnlyAuthSource) Header(context.Context) (string, string, error) {
	gitlab.HeaderCalls++
	if !a.expiry.IsZero() && time.Now().After(a.expiry) {
		return "", "", errors.New("expired")
	}
	return "Authorization", a.token, nil
}
