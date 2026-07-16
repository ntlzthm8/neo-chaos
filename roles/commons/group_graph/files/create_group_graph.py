#!/usr/bin/env python3

import datetime
import os
import random
import string
import sys

import matplotlib.dates as md
import matplotlib.pyplot as plt
import requests

zabbix_api_url = sys.argv[1] + "/api_jsonrpc.php"
zabbix_user = sys.argv[2]
zabbix_password = os.environ['ZABBIX_PASSWORD']

item_ids = {}
for k in sys.argv[3].split(','):
    item_ids.update({k.split(':')[0]: int(k.split(':')[1])})

workflow_started_epoch = int(sys.argv[4])
baseline_window_minutes = int(sys.argv[5])

graph_name = sys.argv[6].replace('_', ' ')

ignored_item_ids = sys.argv[7].split(',')

time_from = workflow_started_epoch - (baseline_window_minutes * 60)
time_till = workflow_started_epoch


def item_type(x, t):
    try:
        t(x)
        return True
    except:
        return False


def generate_name():
    return ''.join(random.choice(string.ascii_uppercase + string.digits) for _ in range(10))


def get_auth_token(user, password):
    return requests.post(zabbix_api_url,
                         json={
                             "jsonrpc": "2.0",
                             "method": "user.login",
                             "params": {
                                 "username": user,
                                 "password": password},
                             "id": 1
                         }).json()["result"]


def get_data_from_api():
    itid_list = []
    for k in item_ids.keys():
        itid_list.append(k)
    return requests.post(zabbix_api_url, json={"jsonrpc": "2.0",
                                               "method": "item.get",
                                               "params": {
                                                   "output": "extend",
                                                   "itemids": list(item_ids.keys()),
                                                   "webitems": "true"
                                               },
                                               "id": 1,
                                               "auth": zabbix_auth_token})


def get_min_max_avg(data):
    ivalues = []
    for d in data:
        if item_type(d["value"], int):
            ivalues.append(int(d["value"]))
        elif item_type(d["value"], float):
            ivalues.append(float(d["value"]))

    return {"avg": sum(ivalues) / len(ivalues),
            "min": min(ivalues),
            "max": max(ivalues)}


# Request host name
def get_hostname(host_id):
    return requests.post(zabbix_api_url, json={"jsonrpc": "2.0",
                                               "method": "host.get",
                                               "params": {
                                                   "output": "extend",
                                                   "hostids": host_id
                                               },
                                               "id": 1,
                                               "auth": zabbix_auth_token})


# Metric values before the workflow start
def get_item_data_before(r_item_type, r_item_id):
    return requests.post(zabbix_api_url, json={"jsonrpc": "2.0",
                                               "method": "history.get",
                                               "params": {
                                                   "output": "extend",
                                                   "history": r_item_type,
                                                   "itemids": r_item_id,
                                                   "time_from": workflow_started_epoch - (baseline_window_minutes * 60),
                                                   "time_till": workflow_started_epoch
                                               },
                                               "id": 1,
                                               "auth": zabbix_auth_token})


# Metric values after the workflow start
def get_item_data_after(r_item_type, r_item_id):
    return requests.post(zabbix_api_url, json={"jsonrpc": "2.0",
                                               "method": "history.get",
                                               "params": {
                                                   "output": "extend",
                                                   "history": r_item_type,
                                                   "itemids": r_item_id,
                                                   "time_from": workflow_started_epoch
                                               },
                                               "id": 1,
                                               "auth": zabbix_auth_token})


# Metric values from the baseline window onward
def get_item_data_from_start(r_item_type, r_item_id):
    return requests.post(zabbix_api_url, json={"jsonrpc": "2.0",
                                               "method": "history.get",
                                               "params": {
                                                   "output": "extend",
                                                   "history": r_item_type,
                                                   "itemids": r_item_id,
                                                   "time_from": workflow_started_epoch - (baseline_window_minutes * 60)
                                               },
                                               "id": 1,
                                               "auth": zabbix_auth_token})


def get_diff_str(start, end, func):
    defer = round(end - start, 5)

    if abs(defer) >= func:
        color = 'class="table-danger">'
    else:
        color = 'class="table-success">'

    if defer == 0:
        return '>' + str(defer)
    elif defer > 0:
        return color + ' +' + str(defer)
    else:
        return color + ' ' + str(defer)


def create_plot(axes_data):
    fig, ax = plt.subplots(figsize=(12, 3))

    for kn, iv in axes_data.items():
        dates = md.date2num(iv['X'])
        ax.plot(dates, iv['Y'], label=kn)

    ax.grid(True)
    # start, end = ax.get_xlim()
    # ax.xaxis.set_ticks(np.arange(start, end, (len(x) / 10)))
    ax.xaxis.set_major_formatter(md.DateFormatter('%H:%M:%S'))
    plt.axvline(x=datetime.datetime.fromtimestamp(workflow_started_epoch + 10800), color='r', linestyle='--',
                label='Workflow start')

    #plt.xticks(rotation=90)
    ax.legend(loc='upper left', prop={'size': 6})
    plt.tight_layout()

    file_name = generate_name()

    plt.savefig('/tmp/zabbix_graph/' + file_name + '.png')
    return file_name


#    plt.show()

if __name__ == '__main__':
    zabbix_auth_token = get_auth_token(zabbix_user, zabbix_password)

    items = get_data_from_api().json()["result"]

    items_dict = {}
    html_table_body = "<tr>" + \
                      "<th>Metric host</th>" + \
                      "<th>Metric name</th>" + \
                      "<th>Type</th>" + \
                      "<th>Before</th>" + \
                      "<th>After</th>" + \
                      "<th>Difference</th>" + \
                      "<th>Threshold</th>" + \
                      "</tr>"
    axes_data = {}
    for item in items:
        before_data = get_item_data_before(item["value_type"], item["itemid"]).json()["result"]
        after_data = get_item_data_after(item["value_type"], item["itemid"]).json()["result"]
        if len(before_data) == 0:
            html_table_body += '<tr>' + \
                               '<td colspan="7">No baseline data found for metric ' + item["name"] + \
                               '</td>' + \
                               '</tr>'
        elif len(after_data) == 0:
            html_table_body += '<tr>' + \
                               '<td colspan="7">No post-start data found for metric ' + item["name"] + \
                               '</td>' + \
                               '</tr>'
        else:
            item_dict = {"item_name": item["name"],
                         "values_before": get_min_max_avg(before_data),
                         "values_after": get_min_max_avg(after_data)
                         }

            if str(item["itemid"]) not in ignored_item_ids:
                html_table_body += '<tr>' + \
                                   '<td rowspan="4">' + str(get_hostname(int(item['hostid'])).json()['result'][0]['host']) + \
                                   '</td>' + \
                                   '<td rowspan="4">' + item["name"] + \
                                   '</td>' + \
                                   '</tr>'

                html_table_body += '<tr>' + \
                                   '<td>min</td>' + \
                                   '<td>' + str(item_dict["values_before"]["min"]) + '</td>' + \
                                   '<td>' + str(item_dict["values_after"]["min"]) + '</td>' + \
                                   '<td ' + \
                                   get_diff_str(item_dict["values_before"]["min"], item_dict["values_after"]["min"],
                                                item_ids[item["itemid"]]) + \
                                   '</td>' + \
                                   '<td rowspan="3" valign="middle">' + str(item_ids[item["itemid"]]) + '</td>' + \
                                   '</tr>'

                html_table_body += '<tr>' + \
                                   '<td>max</td>' + \
                                   '<td>' + str(item_dict["values_before"]["max"]) + '</td>' + \
                                   '<td>' + str(item_dict["values_after"]["max"]) + '</td>' + \
                                   '<td ' + \
                                   get_diff_str(item_dict["values_before"]["max"], item_dict["values_after"]["max"],
                                                item_ids[item["itemid"]]) + \
                                   '</td>' + \
                                   '</tr>'

                html_table_body += '<tr>' + \
                                   '<td>avg</td>' + \
                                   '<td>' + str(item_dict["values_before"]["avg"]) + '</td>' + \
                                   '<td>' + str(item_dict["values_after"]["avg"]) + '</td>' + \
                                   '<td ' + \
                                   get_diff_str(item_dict["values_before"]["avg"], item_dict["values_after"]["avg"],
                                                item_ids[item["itemid"]]) + \
                                   '</td>' + \
                                   '</tr>'

            items_dict.update({item["itemid"]: item_dict})

            # Generate graph
            plot_items = get_item_data_from_start(item["value_type"], item["itemid"]).json()["result"]
            Y = []
            X = []
            for pl_item in plot_items:
                X.append(datetime.datetime.fromtimestamp(int(pl_item["clock"]) + 10800))
                Y.append(float(pl_item["value"]))

            if len(X) == 0:
                Y = [0]
                X = [workflow_started_epoch - (baseline_window_minutes * 60)]

            axes_data.update(
                {str(get_hostname(int(item['hostid'])).json()['result'][0]['host']) + ' ' + item["name"]: {'Y': Y,
                                                                                                           'X': X}})
    image_name = create_plot(axes_data)
    html_table_body = '<tr>' + \
                      '<td colspan="7" align="center"><img src="' + image_name + '.png" class="center"></td>' + \
                      '</tr>' + \
                      html_table_body

    html_metric_data = '<table class="table table-sm" style="width: 95%" align="center">' + \
                       '<tr>' + \
                       '<td class="table-dark" colspan="7" align="center">' + graph_name + '</td>' + \
                       '</tr>' + \
                       html_table_body + \
                       '</table>'
    #    print(html_metric_data)

    # Logout user
    r = requests.post(zabbix_api_url,
                      json={
                          "jsonrpc": "2.0",
                          "method": "user.logout",
                          "params": {},
                          "id": 2,
                          "auth": zabbix_auth_token
                      })

    # print(json.dumps(r.json(), indent=4, sort_keys=True))
    with open("/tmp/zabbix_graph/table_append.txt", "a") as file_object:
        file_object.write(html_metric_data)
