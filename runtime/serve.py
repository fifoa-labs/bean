"""Have the upstream HTTP server drain requests on Docker's SIGTERM."""
import os
import signal

# Both upstream CLIs stop the Cheroot server in their KeyboardInterrupt handler.
signal.signal(signal.SIGTERM, signal.default_int_handler)
signal.signal(signal.SIGINT, signal.default_int_handler)

if os.environ["BEAN_IMAGE"] == "pybean":
    from fava.cli import main
else:
    from rustfava.cli import main

main()
