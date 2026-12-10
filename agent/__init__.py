"""Fuel-price assistant for mainland Portugal (the agent package).

truststore is injected HERE, because this file is the first code that runs on any
`import agent...`, before any HTTP client (Groq, OpenRouter, Nominatim, ORS) exists.
On a network with TLS inspection (e.g. a corporate proxy that re-signs HTTPS with
its own certificate), Python's default certificates reject the connection; the
SDKs then report only "Connection error.". truststore makes Python trust the
operating system's certificate store, which includes the company's certificate.
On a normal network (the cloud server in production) it changes nothing.
"""

import truststore

truststore.inject_into_ssl()