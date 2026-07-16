#!/usr/bin/env python3

import socket
import sys
from datetime import datetime
from datetime import timedelta
import time

checking_host = sys.argv[1]
checking_port = int(sys.argv[2])
checking_time = int(sys.argv[3])

future = datetime.now() + timedelta(seconds=checking_time)


def is_open(ip, port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.connect((ip, int(port)))
        s.shutdown(2)
        return True
    except:
        return False


while future >= datetime.now():
    time.sleep(3)
    if not is_open(checking_host, checking_port):
        sys.exit(1)
