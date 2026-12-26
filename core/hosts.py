PROBE_HOSTS = ('127.0.0.1', 'localhost')


def with_probe_hosts(hosts):
    result = list(hosts)
    for host in PROBE_HOSTS:
        if host not in result:
            result.append(host)
    return result
