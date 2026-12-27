"""The words the server's command takes (APP-1)."""

import argparse


def make_parser() -> argparse.ArgumentParser:
    """The arguments of `python -m harness.app`."""
    parser = argparse.ArgumentParser(prog="homie")
    parser.add_argument("--setup", action="store_true", help="make the main key file, then stop")
    parser.add_argument("--issue-code", dest="issue_codes", action="append", default=[])
    parser.add_argument("--approver-code", dest="approver_codes", action="append", default=[])
    parser.add_argument("--make-trial", action="store_true", help="only for an empty data folder")
    parser.add_argument("--codes", type=int, default=1, help="how many codes for each home named")
    parser.add_argument("--home", default="")
    parser.add_argument("--install", default="", metavar="ITEM_JSON")
    parser.add_argument("--switch-on", dest="switch_on", default="", metavar="ITEM_ID")
    parser.add_argument("--log", default="", metavar="all|problems|TRACE", help="show the log")
    return parser
