"""Importing the agent must make Python trust the OS certificate store (truststore),
or the model SDKs fail behind TLS-inspecting networks with a bare "Connection error."."""

import ssl

import truststore

import agent  # noqa: F401  (the import itself is what is tested)


def test_importing_the_agent_injects_truststore():
    assert ssl.SSLContext is truststore.SSLContext