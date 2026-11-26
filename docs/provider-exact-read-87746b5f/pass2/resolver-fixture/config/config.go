// Dependency double. Does not load a file, environment credential or keyring.
package config

import "net/url"

type Config interface {
	Get(string, string) (string, error)
	GetWithSource(string, string, bool) (string, string, error)
	FixtureProxy() (*url.URL, error)
	FixtureHeaders() (map[string]string, error)
	FixtureKeyring() bool
}

func ResolveHostProxy(c Config, _ string) (*url.URL, error)              { return c.FixtureProxy() }
func ResolveCustomHeaders(c Config, _ string) (map[string]string, error) { return c.FixtureHeaders() }
func HostUsesKeyring(c Config, _ string) bool                            { return c.FixtureKeyring() }
func EnvKeyEquivalence(string) []string                                  { return []string{"GITLAB_TOKEN", "GITLAB_ACCESS_TOKEN"} }
