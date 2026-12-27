"""Record everything and write it to a folder: `python -m docs.walkthrough.record OUT`.

The build runs this in a process of its own, because it puts placeholders in front of four packages. With `--check`
nothing is timed, and an error inside homie is kept as the result of its run instead of ending the recording. With
`--server` the runs go over the network to homie's web server and its encrypted store. That needs homie's packages.
"""

import sys
from pathlib import Path

from docs.walkthrough.make.repo import save
from docs.walkthrough.record import house
from docs.walkthrough.record.home import home, scenes
from docs.walkthrough.record.routes import routes
from docs.walkthrough.record.runs import Runs

if __name__ == "__main__":
    out, checking = Path(sys.argv[1]), "--check" in sys.argv
    house.WATCHED.keep_errors = checking
    if "--server" in sys.argv:
        from docs.walkthrough.record.server import ServerHouse

        house.WATCHED.house = ServerHouse
    save(out, "runs", Runs().all())
    save(out, "routes", routes(timed=not checking))
    save(out, "home", {"acts": scenes()} if checking else home())
