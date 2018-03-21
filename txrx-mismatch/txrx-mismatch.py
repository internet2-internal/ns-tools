#!/usr/bin/env python3

# need both urllib (for cosignhandler) and requests (for tsds - ran into issues with urllib and character escaping)
from cosignhandler import *
from datetime import datetime, timedelta
from pprint import pprint
import argparse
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
        return json.loads(res.read())
    else:
        raise Exception('Entity not found: '+ entity)

def compare(a,b,threshold):
    if a <= 0 or b <= 0:
        return False
    if abs(a-b)/min(a,b) > int(threshold)/100:
        return True
    
def getStats(start, end, threshold, mismatch):
    # Retreive active 100GE backbone (circuit_role_id=67) Layer 2 (circuit_role_id=19) circuits
    url='https://db2.grnoc.iu.edu/cds2/circuit.cgi?method=get_circuits&network_id=14&circuit_role_id=67&circuit_role_id=19&circuit_role_id_logic=AND&circuit_type_name=100GE&status=active'
    circuitsData = apiget(url)

    # Based on circuit_id retrieve endpoints
    for result in circuitsData['results']:
        circuit_id = result['circuit_id']
        url = 'https://db2.grnoc.iu.edu/cds2/circuit.cgi?method=get_circuit_endpoints&circuit_id={0}'.format(circuit_id)
        epData = apiget(url)
        if int(epData['total']) > 2:
            print('More than 2 endpoints, skipping analysis. circuit_id='+circuit_id)
            continue
        
        # Retrieve A and Z side interface stats
        url_tsds = 'https://services.tsds.bldc.grnoc.iu.edu/i2/services/query.cgi?method=query&query=get intf, node, aggregate(values.input, 300, average) as input, aggregate(values.output, 300, average) as output between("{0}", "{1}") by intf, node from interface where'.format(start,end)
        
        url = url_tsds + '( intf = "{0}" and node = "{1}")'.format(epData['results'][0]['interface_name'],epData['results'][0]['node_name'])

        aStats = apiget(url, entity='tsds')

        url = url_tsds + '( intf = "{0}" and node = "{1}")'.format(epData['results'][1]['interface_name'],epData['results'][1]['node_name'])

        zStats = apiget(url, entity='tsds')
        
        stats = {'circuit_id':circuit_id,'start':start,'end':end, 'threshold':threshold, 'aStats':{'aNode':aStats['results'][0]['node'], 'aIntf': aStats['results'][0]['intf'], 'mismatchCount': 0}, 'zStats':{'zNode':zStats['results'][0]['node'], 'zIntf': zStats['results'][0]['intf'], 'mismatchCount': 0}}
        
        for i in range(len(aStats['results'][0]['input'])):
            aInput = aStats['results'][0]['input'][i][1]
            aOutput = aStats['results'][0]['output'][i][1]
            zInput = zStats['results'][0]['input'][i][1]
            zOutput = zStats['results'][0]['output'][i][1]

            if compare(aOutput,zInput,threshold):
                stats['aStats']['mismatchCount'] += 1
            if compare(zOutput,aInput,threshold):
                stats['zStats']['mismatchCount'] += 1
        
        if stats['aStats']['mismatchCount']/len(aStats['results'][0]['input']) > int(mismatch)/100 or stats['zStats']['mismatchCount']/len(zStats['results'][0]['input']) > int(mismatch)/100:
            pprint(stats)
            print()
            
def main(args):
    
    """Called when running txrx-mismatch.py as a script"""
    
    d = datetime.now()
    y = d - timedelta(days=1)
    today = d.strftime("%m/%d/%Y %H:%M:%S UTC")
    yesterday = y.strftime("%m/%d/%Y %H:%M:%S UTC")
    
    parser = argparse.ArgumentParser(description='Queries CDS2 for 100GE Layer 2 circuits and retrieves interface stats from TSDS. Compares the interface data points over the time range, counts the number of data points that differ by more than the TxRx threshold (default=10%), and only alerts when exceeding the mismatch threshold (default=20%) which is calculated on the number of comparisons that failed the TxRx threshold check', epilog='Example: python txrx-mismatch.py -s "03/16/2018 00:00:00 UTC" -e "03/17/2018 00:00:00 UTC" -t 10')
    parser.add_argument('-t','--threshold', help='TxRx difference threshold. ((Tx-Rx)/Rx). Default=10', default=10)
    parser.add_argument('-m','--mismatch', help='Only return hits with a mismatch threshold greater than this value (mismatchCount/[total data points]).  Default=20', default=20)
    parser.add_argument('-s','--start', help='Start time.  Format=MM/DD/YYY HH:MM:SS TZ. Default=(now - 1 day)', default=yesterday)
    parser.add_argument('-e','--end', help='End time.  Format=MM/DD/YYY HH:MM:SS TZ. Default=now', default=today)
    args = parser.parse_args()
    getStats(args.start,args.end,args.threshold,args.mismatch)
    
if __name__ == '__main__':
    main(sys.argv)
