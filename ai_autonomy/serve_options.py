"""Server options shared by the dependency-free launcher and the module CLI."""

from argparse import ArgumentTypeError


def _port(value):
    number = int(value)
    if not 0 <= number <= 65535:
        raise ArgumentTypeError("expected a port between 0 and 65535")
    return number


def add_serve_options(parser):
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=_port, default=8000)
    parser.add_argument("--output", default="runs")
    parser.add_argument("--experiment", help="operator-supplied experiment TOML")
