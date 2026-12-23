# No git: the agent only reads files, and the sandbox's git shim fails on macOS.
. "$(dirname "$0")/../_lib.sh"
copy_tree "$(dirname "$0")/fixture"
