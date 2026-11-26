// Endpoint dependency double; only resolver branching is under test.
package glinstance

const DefaultProtocol = "https"

func APIEndpoint(_ string, p string, h string, s string) string {
	return p + "://" + h + s + "/api/v4/"
}
func GraphQLEndpoint(_ string, p string, h string, s string) string {
	return p + "://" + h + s + "/api/graphql"
}
