# SPDX-License-Identifier: MIT
"""The one exception that crosses a port: adapters wrap OS and library errors in it."""


class PortError(Exception):
    """An I/O operation failed. Services turn it into a Result with an error code."""
