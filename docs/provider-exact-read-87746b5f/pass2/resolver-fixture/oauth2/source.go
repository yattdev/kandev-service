// Dependency double. Does not refresh, write configuration, dial or use OAuth.
package oauth2

import (
	"context"
	"fixture/config"
	"net/http"
	"time"
)

var Constructors int
var HeaderCalls int

type fixtureToken struct{}

func (fixtureToken) FixtureToken(context.Context) (string, error) {
	HeaderCalls++
	return "SYNTHETIC-OAUTH", nil
}
func NewConfigTokenSource(config.Config, *http.Client, string, string, bool) (fixtureToken, error) {
	Constructors++
	return fixtureToken{}, nil
}
func ParseExpiryDate(s string) (time.Time, error) { return time.Parse(time.RFC3339, s) }
