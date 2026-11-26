// SDK dependency doubles; NOT original PAT/OAuth/keyring implementations.
package gitlab

import (
	"context"
	"errors"
)

var HeaderCalls int

type AuthSource interface {
	Header(context.Context) (string, string, error)
}
type Unauthenticated struct{}

func (Unauthenticated) Header(context.Context) (string, string, error) {
	HeaderCalls++
	return "", "", errors.New("no auth")
}

type AccessTokenAuthSource struct{ Token string }

func (a AccessTokenAuthSource) Header(context.Context) (string, string, error) {
	HeaderCalls++
	return "PRIVATE-TOKEN", a.Token, nil
}

type JobTokenAuthSource struct{ Token string }

func (a JobTokenAuthSource) Header(context.Context) (string, string, error) {
	HeaderCalls++
	return "JOB-TOKEN", a.Token, nil
}

type TokenSource interface {
	FixtureToken(context.Context) (string, error)
}
type OAuthTokenSource struct{ TokenSource TokenSource }

func (a OAuthTokenSource) Header(c context.Context) (string, string, error) {
	HeaderCalls++
	v, e := a.TokenSource.FixtureToken(c)
	return "Authorization", v, e
}
