"""General knowledge about which kind of problem can directly lead to which other kinds."""

from causality.signals import SignalKind as Kind

_FAILING = {Kind.ERRORS, Kind.LATENCY}

CAN_CAUSE: dict[Kind, set[Kind]] = {
    Kind.CHANGE: {
        *_FAILING,
        Kind.CPU,
        Kind.MEMORY,
        Kind.OUT_OF_MEMORY,
        Kind.CONNECTION,
        Kind.TIMEOUT,
        Kind.ACCESS_DENIED,
        Kind.OTHER_ERROR,
    },
    Kind.TRAFFIC_RISE: {*_FAILING, Kind.CPU, Kind.MEMORY, Kind.CONNECTION, Kind.TIMEOUT},
    Kind.MEMORY: {*_FAILING, Kind.OUT_OF_MEMORY},
    Kind.CPU: {*_FAILING, Kind.TIMEOUT},
    Kind.OUT_OF_MEMORY: {*_FAILING, Kind.CONNECTION, Kind.TRAFFIC_DROP},
    Kind.DISK_FULL: {*_FAILING, Kind.OTHER_ERROR},
    Kind.NETWORK: {*_FAILING, Kind.CONNECTION, Kind.TIMEOUT},
    Kind.CONNECTION: {*_FAILING, Kind.TIMEOUT},
    Kind.TIMEOUT: {*_FAILING},
    Kind.ACCESS_DENIED: {Kind.ERRORS},
    Kind.OTHER_ERROR: {Kind.ERRORS},
    Kind.LATENCY: {Kind.ERRORS, Kind.TRAFFIC_DROP},
    Kind.ERRORS: {Kind.TRAFFIC_DROP},
    Kind.TRAFFIC_DROP: set(),
}

# These are what users notice. They have a cause but are never the root cause themselves.
SYMPTOMS = {Kind.ERRORS, Kind.LATENCY, Kind.TRAFFIC_DROP}
