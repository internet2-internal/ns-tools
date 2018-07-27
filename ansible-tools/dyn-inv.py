#!/usr/bin/env python3

# need both urllib (for cosignhandler) and requests (for tsds - ran into issues with urllib and character escaping)
from cosignhandler import *
from datetime import datetime, timedelta
from pprint import pprint
import argparse
import codecs
import json
import requests
import sys

# Cosign relies on cookies.
cj = http.cookiejar.MozillaCookieJar('cookies.txt')

# We need an opener that handles cookies and any cosign redirects and
# logins.
opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(cj),
        # Here's the CosignHandler.
        CosignHandler('https://weblogin.grnoc.iu.edu/cosign-bin/cosign.cgi',
            cj,
            CosignPasswordMgr(),
            save_cookies=True
        )
)

def apiget(url, entity='cds2'):
    """GET url and return JSON dictionary"""
    if entity == 'tsds':
        return requests.get(url).json()
    elif entity == 'cds2':
        req = urllib.request.Request(url)
        res = opener.open(req)
        reader = codecs.getreader("utf-8")
        return json.load(reader(res))
    else:
        raise Exception('Entity not found: '+ entity)

def dynamicInventory(args):
    inventory = {}
    node_role_code_group = []
    device_type_vendor_group = []
    device_type_model_number_group = []
    url='https://db2.grnoc.iu.edu/cds2/node.cgi?method=get_nodes&network_id=14&status=active'
    dbInventory = apiget(url)
    results = dbInventory['results']
    for entry in results:
        node_role_code = entry['node_role_code']
        device_type_vendor = entry['device_type_vendor']
        device_type_model_number = entry['device_type_model_number']
        device_name = entry['name']
        if node_role_code in ['rtr','rtsw','sdn-sw']:
            if node_role_code not in node_role_code_group:
                node_role_code_group.append(node_role_code)
                inventory = { node_role_code : {'hosts':[]}}
                inventory[node_role_code]['hosts'].append(device_name)
            else:
                inventory[node_role_code]['hosts'].append(device_name)
        # if device_type_vendor not in device_type_vendor_group:
        #     device_type_vendor_group.append(device_type_vendor)
        #     inventory = { device_type_vendor : {'hosts':[]}}
        #     inventory[device_type_vendor]['hosts'].append(device_name)
        # else:
        #     inventory[device_type_vendor]['hosts'].append(device_name)
        # if device_type_model_number not in device_type_model_number_group:
        #     device_type_model_number_group.append(device_type_model_number)
        #     inventory = { device_type_model_number : {'hosts':[]}}
        #     inventory[device_type_model_number]['hosts'].append(device_name)
        # else:
        #     inventory[device_type_model_number]['hosts'].append(device_name)
    print(json.dumps(inventory))

#device_type_vendor='Juniper'
#device_type_model_number='MX960'
#node_role_code='rtsw'

def main(args):
    
    """Called when running dyn-inv.py as a script"""
	
    parser = argparse.ArgumentParser()
    parser.add_argument('--list', action = 'store_true')
    parser.add_argument('--host', action = 'store')
    args = parser.parse_args()
    # Get the inventory.
    dynamicInventory(args)

if __name__ == '__main__':
    main(sys.argv)
