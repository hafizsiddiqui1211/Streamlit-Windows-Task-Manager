import sys
from pathlib import Path


def main():
    """Start the app, bound to this computer only unless overridden."""
    from streamlit.web import cli

    app = Path(__file__).with_name("app.py")
    sys.argv = ["streamlit", "run", str(app), "--server.address=localhost",
                "--browser.gatherUsageStats=false", *sys.argv[1:]]
    sys.exit(cli.main())
