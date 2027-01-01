"""Which names resolve, and how."""

import json

from capabilities import RoleVars, run


def test_lookups_reach_nextdns_over_tls() -> None:
    # NextDNS's own test page tells how the lookup of its name arrived.
    answer = json.loads(run("curl --silent --show-error --location https://test.nextdns.io"))
    assert answer["status"] == "ok", answer
    assert answer["protocol"] == "DOT", answer


def test_a_public_name_resolves_encrypted() -> None:
    output = run("resolvectl query --cache=no fedoraproject.org")
    assert "encrypted transport: yes" in output, output


def test_a_short_name_resolves_in_the_search_domain(role_vars: RoleVars) -> None:
    # NextDNS answers for every name in this domain.
    output = run("resolvectl query --cache=no capability-test")
    assert f"capability-test.{role_vars['nextdns_search_domain']}" in output, output
