"""Record everything and write it to a folder: `python -m docs.walkthrough.record OUT`.

The build runs this in a process of its own, because it puts placeholders in front of four packages.
"""

import sys
from pathlib import Path

from docs.walkthrough.make.repo import save
from docs.walkthrough.record.home import home
from docs.walkthrough.record.routes import routes
from docs.walkthrough.record.runs import Runs

if __name__ == "__main__":
    out = Path(sys.argv[1])
    save(out, "runs", Runs().all())
    save(out, "routes", routes())
    save(out, "home", home())
