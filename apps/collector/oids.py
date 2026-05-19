COMMON_OIDS = {
    "sysUpTime": "1.3.6.1.2.1.1.3.0",
    "sysDescr": "1.3.6.1.2.1.1.1.0",
    "sysName": "1.3.6.1.2.1.1.5.0",
    "ifNumber": "1.3.6.1.2.1.2.1.0",
}

INTERFACE_TABLE_OIDS = {
    "ifDescr": "1.3.6.1.2.1.2.2.1.2",
    "ifOperStatus": "1.3.6.1.2.1.2.2.1.8",
    "ifAdminStatus": "1.3.6.1.2.1.2.2.1.7",
    "ifSpeed": "1.3.6.1.2.1.2.2.1.5",
    "ifInOctets": "1.3.6.1.2.1.2.2.1.10",
    "ifOutOctets": "1.3.6.1.2.1.2.2.1.16",
    "ifInErrors": "1.3.6.1.2.1.2.2.1.14",
    "ifOutErrors": "1.3.6.1.2.1.2.2.1.20",
    "ifInDiscards": "1.3.6.1.2.1.2.2.1.13",
    "ifOutDiscards": "1.3.6.1.2.1.2.2.1.19",
}

# 64-bit high-capacity counters — preferred for 1 Gbps+ links
IF_HC_OIDS = {
    "ifHCInOctets": "1.3.6.1.2.1.31.1.1.1.6",
    "ifHCOutOctets": "1.3.6.1.2.1.31.1.1.1.10",
    "ifAlias": "1.3.6.1.2.1.31.1.1.1.18",
}

# Cisco-specific
CISCO_CPU_OID = "1.3.6.1.4.1.9.9.109.1.1.1.1.3"
CISCO_MEM_USED = "1.3.6.1.4.1.9.9.48.1.1.1.5"
CISCO_MEM_FREE = "1.3.6.1.4.1.9.9.48.1.1.1.6"
