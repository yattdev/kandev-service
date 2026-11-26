// Dependency double. Logs are captured in memory, never printed.
package dbg

import "fmt"

var Logs []string

func Debugf(format string, args ...any) { Logs = append(Logs, fmt.Sprintf(format, args...)) }
