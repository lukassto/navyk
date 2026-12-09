# SPDX-License-Identifier: MIT
# Names that vulture cannot see being used, each with the reason. Empty on purpose:
# every name is used in plain sight.

import sys

# Read by the interpreter, not by our code: the entry scripts set it so no bytecode is written.
_ = sys.dont_write_bytecode
