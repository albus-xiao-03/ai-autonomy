"""Report and publish the pinned operator client after uvicorn acquires its listener."""

import ipaddress
import logging
import os
from pathlib import Path

import uvicorn

from .api import create_app
from .client_build import publish_client, select_client


def serve(args, binding):
    generation = os.environ.pop("AI_AUTONOMY_CLIENT_GENERATION", None)
    web = Path(__file__).resolve().parent.parent / "web"
    client = select_client(web, generation)
    app = create_app(
        args.output,
        observation_filter=binding,
        frontend=client,
        close_binding=binding.close if binding is not None else None,
    )
    log = logging.getLogger("uvicorn.error")

    class OperatorServer(uvicorn.Server):
        def _log_started_message(self, listeners):
            if generation:
                publish_client(client)
            super()._log_started_message(listeners)
            for listener in listeners:
                host, port, *_ = listener.getsockname()
                address = ipaddress.ip_address(host)
                if address.is_unspecified:
                    host = "127.0.0.1" if address.version == 4 else "::1"
                if address.version == 6:
                    host = f"[{host}]"
                log.info("Browser URL http://%s:%s/", host, port)

    server = OperatorServer(
        uvicorn.Config(app, host=args.host, port=args.port, ws="websockets-sansio")
    )
    try:
        server.run()
    except KeyboardInterrupt:
        # Match uvicorn.run after its lifespan and listener have shut down.
        pass
