# A collection of random routines I use frequently
import yaml
import requests
# https://oxylabs.io/blog/python-requests-retry
from requests.adapters import HTTPAdapter
from urllib3.util import Retry
import json
import re
import os
from bento_meta.model import Node, Property, Term, Tag, Edge
from bento_mdf import MDFWriter
import pandas as pd
import logging
import time
from datetime import datetime

#Define a class to emit log files across all threads



def readYAML(yamlfile):
    """This method reads a YAML file and returns a JSON object AND NOTHING ELSE

    :param yamlfile: A full path to the yaml file to be parsed
    :type yamlfile: String
    :return: A JSON object/dictionary representing the YAML file content
    :rtype: dictionary
    """

    with open(yamlfile) as f:
        #yamljson = yaml.load(f, Loader=yaml.FullLoader)
        yamljson = yaml.safe_load(f)
    return yamljson




def writeYAML(filename, jsonobj, sort=False):
    """Takes a filename and JSON object/dictionary and writes out a basic yaml file

    :param filename: A full path to the output file.
    :type filename: String
    :param jsonobj: A dictionary to be written as YAML.
    :type jsonobj: Dictionary
    :param sort: Alphabetically sort keys.  Optional and default is False.
    :type sort: Boolean
    """

    with open(filename, 'w') as f:
        yaml.safe_dump(jsonobj, f, sort_keys=sort)
    f.close()




def getCDERecord(cde_id, cde_version=None, logger:logging = None):
    """Queries the caDSR API with a CDE identifier and optional version, returns the full JSON object.  If no version is given, returns whatever the latest version is.

    :param cde_id: CDE Public identifier
    :type cde_id: Integer
    :param cde_version: The version of the CDE to be queried.  If not supplied the latest version will be returned
    :type cde_version: String, optional
    :param logger: An instantiated Python logging instance.  Defaults to None.
    :type logger: Python logging
    :return: If status_code == 200, a JSON object that is the full CDE record
    :rtype: dictionary
    :return: If status_code != 200, a string with error code and message
    :rtype: string
    :return: If HTTP error, the requests.HTTPError object
    :rtype: request.HTTPError
    """

    if cde_version is None:
        url = "https://cadsrapi.cancer.gov/rad/NCIAPI/1.0/api/DataElement/"+str(cde_id)
    else:
        url = "https://cadsrapi.cancer.gov/rad/NCIAPI/1.0/api/DataElement/"+str(cde_id)+"?version="+str(cde_version)
    headers = {'accept': 'application/json'}
    try:
        retry = Retry(total=5, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])
        adapter = HTTPAdapter(max_retries=retry)
        session = requests.Session()
        session.mount('https://', adapter)
        results = session.get(url=url, headers=headers, timeout=180)
    except requests.exceptions.HTTPError as e:
        return (f"HTTPError:\n{e}")
    if results.status_code == 200:
        results = json.loads(results.content.decode())
        if logger is not None:
            logger.info(f"CDE Query results: {results}")
        return results
    else:
        if logger is not None:
            logger.error(f"CDE Query Error Code: {results.status_code}\n{results.content}")
        return (f"Error Code: {results.status_code}\n{results.content}")


def getCDEInfo(cdeid, version=None, logger:logging = None):
    """Instead of the full record, this just returns the CDE Name, CDE Definition, and CDE version.  If no version is supplied, the latest version is returned.  Used mostly in conjunction with MDF models.
    Updated to include CDE Type, which has "Enumerated" as a value if htere is a PV list, and CDE Data Type which is the normal data type for the field, like Character.

    :param cde_id: CDE Public identifier
    :type cde_id: Integer
    :param cde_version: The version of the CDE to be queried.  If not supplied the latest version will be returned
    :type cde_version: String, optional
    :param logger: An instantiated Python logging instance.  Defaults to None.
    :type logger: Python logging
    :return: If status_code == 200, A Python dictionary containing the keys "cdename", "cdedef", "cdever", "cdetype", "cdedatatype"
    :rtype: Dictionary ('cdename':name of the CDE, 'cdedef': CDE defintion, 'cdever': CDE version, 'cdetype': CDE Type (Enumerated, etc), 'cdedatatype': CDE Data type (Char, etc.))
    :return: If status_code != 200, a string with error code and message
    :rtype: string
    :return: If HTTP error, the requests.HTTPError object
    :rtype: request.HTTPError
    """

    definition = None
    cdename = None
    cdeversion = None
    if version is None:
        url = "https://cadsrapi.cancer.gov/rad/NCIAPI/1.0/api/DataElement/"+str(cdeid)
    else:
        url = "https://cadsrapi.cancer.gov/rad/NCIAPI/1.0/api/DataElement/"+str(cdeid)+"?version="+str(version)
    headers = {'accept':'application/json'}
    
    if logger is not None:
        logger.info(f"CDE URL: {url}")

    try:
        retry = Retry(total=5, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])
        adapter = HTTPAdapter(max_retries=retry)
        session = requests.Session()
        session.mount('https://', adapter)
        results = session.get(url=url, headers=headers, timeout=180)
    except requests.exceptions.HTTPError as e:
        if logger is not None:
            logger.error(f"Requests HTTPError: {e}")
        print(e)
    if results.status_code == 200:
        results = json.loads(results.content.decode())
        if results['DataElement'] is not None:
            if 'preferredName' in results['DataElement']:
                cdename = results['DataElement']['preferredName']
            else:
                cdename = results['DataElement']['longName']
            if 'preferredDefinition' in results['DataElement']:
                definition = results['DataElement']['preferredDefinition']
            else:
                definition = results['DataElement']['definition']
            cdeversion = results['DataElement']['version']
            if 'ValueDomain' in results['DataElement']:
                if 'type' in results['DataElement']['ValueDomain']:
                    cdetype = results['DataElement']['ValueDomain']['type']
                else:
                    cdetype = None
            else:
                cdetype = None
            if 'ValueDomain' in results['DataElement']:
                if 'dataType' in results['DataElement']['ValueDomain']:
                    cdedatatype = results['DataElement']['ValueDomain']['dataType']
                else:
                    cdedatatype = None
            else:
                cdedatatype = None
            
            infodata = {'cdename':cdename, 'cdedef':definition, 'cdever':cdeversion, 'cdetype': cdetype, 'cdedatatype': cdedatatype}
            if logger is not None:
                logger.info(f"Returning CDE info: {infodata}")
            return infodata
    else:
        if logger is not None:
            logger.error(f"CDE Query Error Code: {results.status_code}\n{results.content}")
            return (f"Error Code: {results.status_code}\n{results.content}")
    



def getCDEPVList(cdeid, version=None, logger:logging=None):
    """ This will query the caDSR API with the provided CDE ID and version and return the permissible value list if there is one.  If no version is supplied, the latest version is returned.
    
    :param cde_id: CDE Public identifier
    :type cde_id: Integer
    :param cde_version: The version of the CDE to be queried.  If not supplied the latest version will be returned
    :type cde_version: String, optional
    :param logger: An instantiated Python logging instance.  Defaults to None.
    :type logger: Python logging
    :rtype: List of permissible values, None if no permissible values found.   
    """
    if version is None:
        url = "https://cadsrapi.cancer.gov/rad/NCIAPI/1.0/api/DataElement/"+str(cdeid)
    else:
        url = "https://cadsrapi.cancer.gov/rad/NCIAPI/1.0/api/DataElement/"+str(cdeid)+"?version="+str(version)
    headers = {'accept':'application/json'}

    try:
        retry = Retry(total=5, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])
        adapter = HTTPAdapter(max_retries=retry)
        session = requests.Session()
        session.mount('https://', adapter)
        results = session.get(url=url, headers=headers, timeout=180)
    except requests.exceptions.HTTPError as e:
        if logger is not None:
            logger.error(f"HTTPError: {e}")
        print(e)
    if results.status_code == 200:
        pvlist = []
        results = json.loads(results.content.decode())
        if results['DataElement']['ValueDomain']['type'] == 'Enumerated':
            for pventry in results['DataElement']['ValueDomain']['PermissibleValues']:
                pvlist.append(pventry['value'])
            if logger is not None:
                logger.info(f"PVlist: {pvlist}")
            return pvlist
        else:
            return None
    else:
        if logger is not None:
            logger.error(f"Error Status Code: {results.status_code}")
        return [f"Error Status Code: {results.status_code}"]




def runBentoAPIQuery(url, query, variables=None, logger:logging=None):
    """Runs a GrpahQL Query against the Bento instance specified in the URL
    
    :param url: URL of the Bento instance API.  Using "gc", "ctdc", or "icdc" will use the correct URL for those DCs automatically
    :type url: URL
    :param query: A valid GraphQL query. 
    :type query: String
    :param variables: a JSON object containing any variables for the provided query
    :type variables: dictionary, optional
    :param logger: An instantiated Python logging instance.  Defaults to None.
    :type logger: Python logging
    :return: If status_code == 200, a JSON object that is the full query response
    :rtype: dictionary
    :return: If status_code != 200, a string with error code and message
    :rtype: string
    :return: If HTTP error, the requests.HTTPError object
    :rtype: request.HTTPError
    """
    
    urllist = {
        'gc': "https://general.datacommons.cancer.gov/v1/graphql/",
        'ctdc': "https://clinical.datacommons.cancer.gov/v1/graphql/",
        'icdc': "https://caninecommons.cancer.gov/v1/graphql/"
    }
    
    if url in urllist.keys():
        url = urllist[url]
    if logger is not None:
        logger.info(f"Query URL: {url}")
        if variables is not None:
            logger.info(f"Query variables: {variables}")
        
    headers = {'accept': 'application/json'}
    try:
        retry = Retry(total=5, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])
        adapter = HTTPAdapter(max_retries=retry)
        session = requests.Session()
        session.mount('https://', adapter)
        if variables is None:
            results = session.post(url=url, headers=headers, json={'query':query}, timeout=180)
        else:
            results = session.post(url=url, headers=headers, json={'query': query, 'variables': variables}, timeout=180)
            logger.info(f"Raw results: {results}")
    except requests.exceptions.HTTPError as e:
        if logger is not None:
            logger.error(f"HTTPError: {e}")
        return (f"HTTPError:\n{e}")
        
    if results.status_code == 200:
        results = json.loads(results.content.decode())
        if logger is not None:
            logger.info(f"Query results: {results}")
        return results
    else:
        if logger is not None:
            logger.error(f"Error Code: {results.status_code}\n{results.content}")
        return (f"Error Code: {results.status_code}\n{results.content}")



def dhApiQuery(url, apitoken, query, variables=None, logger:logging=None):
    """Runs queries against the Data Hub Submission Portal API

    :param url: URL of the Submission Portal API
    :type url: URL
    :param apitoken: API Access token obtained from the Submission Portal
    :type apitoken: String
    :param query: A valid GraphQL query
    :type query: String
    :param variables: a JSON object containing any variables for the provided query
    :type variables: dictionary, optional
    :param logger: An instantiated Python logging instance.  Defaults to None.
    :type logger: Python logging
    :return: If status_code == 200, a JSON object that is the full query response
    :rtype: dictionary
    :return: If status_code != 200, a string with error code and message
    :rtype: string
    :return: If HTTP error, the requests.HTTPError object
    :rtype: request.HTTPError
    """
    headers = {"Authorization": f"Bearer {apitoken}"}
    try:
        retry = Retry(total=5, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])
        adapter = HTTPAdapter(max_retries=retry)
        session = requests.Session()
        session.mount('https://', adapter)
        if variables is None:
            result = session.post(url=url, headers=headers, json={"query": query}, timeout=160)
        else:
            result = session.post(url=url, headers=headers, json={"query": query, "variables": variables}, timeout=160)
        if result.status_code == 200:
            return result.json()
        else:
            if logger is not None:
                logger.error(f"Status Code: {result.status_code}\n{result.content}")
            return (f"Status Code: {result.status_code}\n{result.content}")
    except requests.exceptions.HTTPError as e:
        if logger is not None:
            logger.error(f"HTTPError: {e}")
        return (f"HTTPError: {e}")




def dhAPICreds(tier, logger:logging=None):
    """A simple way to retrieve the Data Hub submission URLs and API tokens

    :param tier: A string for the tier to return.  Must be one of prod, stage, qa, qa2, dev, dev2
    :type tier: String
    :param logger: An instantiated Python logging instance.  Defaults to None.
    :type logger: Python logging
    :return url: The URL for the requested tier
    :rtype: URL
    :return token: The API access token for the tier.
    :rtype: dictionary
    """
    urls = {
        'prod': 'https://hub.datacommons.cancer.gov/api/graphql',
        'stage': 'https://hub-stage.datacommons.cancer.gov/api/graphql',
        'qa': 'https://hub-qa.datacommons.cancer.gov/api/graphql',
        'qa2': 'https://hub-qa2.datacommons.cancer.gov/api/graphql',
        'dev': 'https://hub-dev.datacommons.cancer.gov/api/graphql',
        'dev2': 'https://hub-dev2.datacommons.cancer.gov/api/graphql',
        'localtest': 'https://this.is.a.test/url/graphql'
    }
    
    apikeys = {
        'prod': 'PRODAPI',
        'stage': 'STAGEAPI',
        'qa': 'QAAPI',
        'qa2': 'QA2API',
        'dev': 'DEVAPI',
        'dev2': 'DEV2API',
        'localtest': 'LOCALTESTAPI'
    }
    
    if tier in urls.keys():
        return {'url': urls[tier], 'token': os.getenv(apikeys[tier])}
    else:
        if logger is not None:
            logger.error(f"Tier {tier} is not valid")
        return {'url': None, 'token': None}




def getSTSCCPVs(id = None, version = None, model = False, logger:logging=None):
    """Uses the STS server to get permissible values and concept codes stored in MDB.  Easier than parsing the caDSR stuff. NOTE:  STS is only available on the NIH network
    
    :param id:  The CDE ID or the name/handle of the model.  Examples 'CDS', 'CTDC', 'ICDC'
    :type id: String
    :param version: The version number of the CDE or model
    :type modelversion: String
    :param model: Set to True to query for all PVs in a model.  False (default) for all PVs in a CDE
    :type model: Boolean
    :param logger: An instantiated Python logging instance.  Defaults to None.
    :type logger: Python logging
    :rtype: Dictionary of {concept code:permissible value}
    """

    base_url = "https://sts.cancer.gov/v2/terms/"
    headers = {'accept': 'application/json'}
    url = None
    
    if model:
        query = f"model-pvs/{id}/{version}/pvs"
    else: 
        if version is None:
            version = "1.00"
        query = f"cde-pvs/{id}/{version}/pvs"
        
    url = base_url+query
    if logger is not None:
        logger.info(f"STSURL: {url}")
    headers = {'accept': 'application/json'}
    final = {}
    try:
        retry = Retry(total=5, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])
        adapter = HTTPAdapter(max_retries=retry)
        session = requests.Session()
        session.mount('https://', adapter)
        result = session.get(url=url, headers=headers, timeout=160)

        if result.status_code == 200:
            # Need to do the parsing here
            cdejson = result.json()[0]
            if type(cdejson['CDECode']) is list:
                if len(cdejson['permissibleValues'][0]) > 0:
                    for pv in cdejson['permissibleValues'][0]:
                        final[pv['ncit_concept_code']] = pv['value']
                else:
                    final = None
            elif len(cdejson['permissibleValues']) > 0:
                for pv in cdejson['permissibleValues']:
                    final[pv['ncit_concept_code']] = pv['value']
            else:
                final = None
            return final
        else:
            if logger is not None:
                logger.error(f"Error: {result.status_code}\n{result.content}")
            return (f"Error: {result.status_code}\n{result.content}")
    except requests.exceptions.HTTPError as e:
        if logger is not None:
            logger.error(f"HTTP Error: {e}")
        return (f"HTTP Error: {e}")





def getSTSPVList(cdeid, cdeversion, logger:logging=None):
    """Uses STS to get a list of permissible values for a CDE ID and version.  NOTE:  STS is only available on the NIH network

    :param cdeid:  The CDE public ID
    :type id: String
    :param cdeversion: The version number of the CDE
    :type modelversion: String
    :param logger: An instantiated Python logging instance.  Defaults to None.
    :type logger: Python logging
    :rtype: List of [permissible value]
    """

    base_url = "https://sts.cancer.gov/v2/terms/"
    headers = {'accept': 'application/json'}
    url =  base_url+f"cde-pvs/{cdeid}/{cdeversion}/pvs"
    if logger is not None:
        logger.info(f"(STSURL: {url}")

    try:
        retry = Retry(total=5, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])
        adapter = HTTPAdapter(max_retries=retry)
        session = requests.Session()
        session.mount('https://', adapter)
        result = session.get(url=url, headers=headers, timeout=160)
        
        if result.status_code == 200:
            pvlist = []
            cdejson = result.json()[0]
            # If there is a list of CDE codes in the returned data, the PVs are also in a list
            if type(cdejson['CDECode']) is list:
                for entry in cdejson['permissibleValues']:
                    for pventry in entry:
                        if len(pventry) > 0:
                         pvlist.append(pventry['value'])
            else:
                # This is the normal approach.  If no PVs, an empty list is returned
                if len(cdejson['permissibleValues']) > 0:
                    for pv in cdejson['permissibleValues']:
                        pvlist.append(pv['value'])
        else:
            if logger is not None:
                logger.error(f"Error: {result.status_code}\n{result.content}")
            return (f"Error: {result.status_code}\n{result.content}")

        return pvlist
    except requests.exceptions.HTTPError as e:
        if logger is not None:
            logger.error(f"HTTP Error: {e}")
        return (f"HTTP Error: {e}")



def getSTSPVListByProperty(modelhandle, propertyhandle, modelversion=None, includeSynonyms = False,  logger:logging=None):
    """Uses STS to get a list of PVs based on the model and property names.  Will includ nullCDE values if the model indicates they are used
    
    :param modelhandle: The name of the model, like GC, CTDC, ICDC, etc.
    :type modelhanlde: String
    :param propertyhandle: The name of the propety
    :type propertyhandle: String
    :param modelversion: Optional, the version of the model to query
    :type modelversion: String X.Y.Z
    :param includeSynonyms: Optional, set to True to return a list of dictionary [{PV:[list of synonyms]}]
    :param logger: An instantiated Python logging instance.  Defaults to None.
    :type logger: Python logging
    :rtype: List of permissible values or list of dictionary containinf PVs and synonyms
    """
    
    if modelversion is not None:
        url = f"https://sts.cancer.gov/v2/terms/model-pvs/{modelhandle}/{propertyhandle}?version={modelversion}&skip=0&limit=0"
    else:
        url = f"https://sts.cancer.gov/v2/terms/model-pvs/{modelhandle}/{propertyhandle}?skip=0&limit=0"
    headers =  {'accept': 'application/json'}
    if logger is not None:
        logger.info(f"STSURL: {url}")
    try:
        retry = Retry(total=5, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])
        adapter = HTTPAdapter(max_retries=retry)
        session = requests.Session()
        session.mount('https://', adapter)
        result = session.get(url=url, headers=headers, timeout=160)
        
        if result.status_code == 200:
            pvlist = []
            pvjson = result.json()[0]
            for pv in pvjson['permissibleValues']:
                if includeSynonyms:
                    pvlist.append({pv['value']:pv['synonyms']})
                else:
                    pvlist.append(pv['value'])

            return pvlist
        else:
            if logger is not None:
                logger.error(f"Error: {result.status_code}\n{result.content}")
            return(result.json())
    except requests.exceptions.HTTPError as e:
        if logger is not None:
            logger.error(f"HTTPError: {e}")
        return (f"HTTP Error: {e}")



def cleanString(inputstring, leavewhitespace=False):
    """Removes non-printing characters and whitespaces from strings
    
        :param string inputstring: The string to be processed
        :type intputstring: String
        :param leavewhitespace: Boolean, if True, uses regex [\\n\\r\\t?]+.  If False, uses regex [\\W]+
        :type leavewhitespace: Boolean, optional, default False
        :return: Processed string
        :rtype: String
    """

    if leavewhitespace:
        outputstring = re.sub(r"[\n\r\t?]+", '', inputstring)
        outputstring.rstrip()
    else:
        outputstring = re.sub(r"[\W]+", '', inputstring)
    return outputstring





def mdfAddNodes(mdfmodel, nodelist, logger:logging=None):
    """Adds node objects to an MDF model object

    :param mdfmodel: An MDF model object to which nodes will be added
    :type mdfmodel: MDF model object
    :param nodelist: A list of node names to be added to the MDF model
    :type nodelist: List of String
    :param logger: An instantiated Python logging instance.  Defaults to None.
    :type logger: Python logging
    :return: MDF Model with additional nodes added
    :rtype: MDF Model object
    """

    for nodename in nodelist:
        if logger is not None:
            logger.info(f"Adding node {nodename}")
        mdfmodel.add_node(Node({'handle': nodename}))
    return mdfmodel




def mdfAddProperty(mdfmodel, node_prop_dict, add_node = False, logger:logging=None):
    """Adss property objects to an MDF model object.  If requested, missing nodes will be added

    :param mdfmodel: An MDF model object to which nodes will be added
    :type mdfmodel: MDF model object
    :param node_prop_dict: A dictionary with an individual node name as key and a list of dictionaries containing property information {nodename:[{propery_description}]}
    :type node_prop_dict: Dictionary
    :param property_description: A dicionary {prop:property_name, isreq: Yes or No indictating if property is required, iskey: Yes or No indicating if property is key for the node,  'val': The property data type or 'value_set' if Enums are to be added, 'desc': Property description}
    :type property_description: Dictionary
    :param add_node: If set to true, any nodes found in node_prop_dict that are not already in the model will be added.
    :type add_node:  Boolean, default is False
    :param logger: An instantiated Python logging instance.  Defaults to None.
    :type logger: Python logging
    :return: MDF Model with additional properties added
    :rtype: MDF Model object
    """

    for node, properties in node_prop_dict.items():
        if add_node:
            if node not in list(mdfmodel.nodes):
                mdfmodel = mdfAddNodes(mdfmodel, [node])
        for prop_info in properties:
            propdict = {'handle': prop_info['prop'],
                                "_parent_handle": node,
                                'is_required': prop_info['isreq'],
                                'value_domain': prop_info['val'],
                                'desc': prop_info['desc']}
            if 'iskey' in prop_info:
                propdict['is_key'] = prop_info['iskey']
            if logger is not None:
                logger.info(f"Node: {node}\tPropinfo: {propdict}")
            propobj = Property(propdict)
            nodeobj = mdfmodel.nodes[node]
            mdfmodel.add_prop(nodeobj, propobj)
    return mdfmodel



def mdfBuildProperty(node, prop_info, logger:logging=None):
    '''Builds and returns an MDF Property Object
        :param node_prop_dict: A dictionary with an individual node name as key and a list of dictionaries containing property information {nodename:[{propery_description}]}
        :type node_prop_dict: Dictionary
        :param property_info: A dicionary {prop:property_name, isreq: Yes or No indictating if property is required, iskey: Yes or No indicating if property is key for the node,  'val': The property data type or 'value_set' if Enums are to be added, 'desc': Property description}
        :type property_info: Dictionary
        :param logger: An instantiated Python logging instance.  Defaults to None.
        :type logger: Python logging
        :return: An MDF Property Object
        :rtype: MDF Property object
    '''
    propdict = {'handle': prop_info['prop'],
                "_parent_handle": node,
                'is_required': prop_info['isreq'],
                'value_domain': prop_info['val'],
                'desc': prop_info['desc']}
    if 'iskey' in prop_info:
        propdict['is_key'] = prop_info['iskey']
    if logger is not None:
        logger.info(f"Propertyinfo: {propdict}")
    propobj = Property(propdict)
    return propobj



def mdfAddEDP(mdfmodel, nodename, propname, edppdict, logger:logging=None):
    """NEW!  Adds an Enum section to request an EDP association.  This should be the same as mdfAnnotateTerms but instead adds the info to an Enum section.
    
    :param mdfmodel: An MDF model object to which nodes will be added
    :type mdfmodel: MDF model object
    :param nodename: The name of the node the property belongs to
    :type nodename: String
    :param propname: The name of the property to add Enums
    :type propename: String
    :param edpdict:  A dictionary containing the information for the EDP. {'handle': property name, 'value':EDP name, 'origin_version': EDP version, 'origin_name': Source of the EDP, 'origin_id':EDP idenfier, 'origin_definition': EDP Definition}
    :type edpdict: Dictionary
    :param logger: An instantiated Python logging instance.  Defaults to None.
    :type logger: Python logging
    :return: MDF Model with ENUMS added.  Returns original model if node or property doesn't exist.
    :rtype: MDF Model object
    """
    
    if (nodename, propname) in list(mdfmodel.props):
        termobj = Term(edppdict)
        propobj = mdfmodel.props[(nodename, propname)]
        if propobj.value_domain != 'value_set':
            propobj.value_domain = 'value_set'
        mdfmodel.add_edp_term(propobj, termobj)
        if logger is not None:
            logger.info(f"Node: {nodename} Prop: {propname} EDP: {edppdict}")
    return mdfmodel



        
def mdfAddEnums(mdfmodel, nodename, propname, enumlist, logger:logging=None):
    """Adds an ENUM section to an existing property.

    :param mdfmodel: An MDF model object to which nodes will be added
    :type mdfmodel: MDF model object
    :param nodename: The name of the node the property belongs to
    :type nodename: String
    :param propname: The name of the property to add Enums
    :type propename: String
    :param enumlist: The list of enumerated values to be added to the ENUM section
    :type enumlist: List of string
    :param logger: An instantiated Python logging instance.  Defaults to None.
    :type logger: Python logging
    :return: MDF Model with ENUMS added.  Returns original model if node or property doesn't exist.
    :rtype: MDF Model object
    """

    # Check that the node and property exist
    if nodename in list(mdfmodel.nodes):
        if (nodename, propname) in list(mdfmodel.props):
            propobj = mdfmodel.props[nodename, propname]
            if propobj.value_domain != 'value_set':
                propobj.value_domain = 'value_set'
            if logger is not None:
                logger.info(f"Enum list: {enumlist}")
            mdfmodel.add_terms(propobj, *enumlist)
    return mdfmodel




def mdfAnnotateTerms(mdfmodel, nodename, propname, termdict, logger:logging=None):
    """Adds a CDE Term section to an existing property. Note that this is slightly different from mdfAddTerms which creates a separat Term secion and doesn't annotate the property.  In essence, this only matters when the MDF is saved to a YAML file.  With Annotation the Terms are visible with the Properties, with mdfAddTerms, they're not

    :param mdfmodel: An MDF model object to which terms will be added
    :type mdfmodel: MDF model object
    :param propname: The name of the property to add Enums
    :type propename: String
    :param termdict: A dictionary containing the information for the CDE. {'handle': property name, 'value':cde name, 'origin_version': cde version, 'origin_name': Source of the CDE, 'origin_id':cde idenfier, 'origin_definition': CDE Definition}
    :type termdict: Dictionary
    :param logger: An instantiated Python logging instance.  Defaults to None.
    :type logger: Python logging
    :return: MDF Model with Term added.  Returns original model if the property doesn't exist.
    :rtype: MDF Model object
    """
    
    if (nodename, propname) in list(mdfmodel.props):
        termobj = Term(termdict)
        propobj = mdfmodel.props[(nodename, propname)]
        if logger is not None:
            logger.info(f"Annotating Node: {nodename}  Prop: {propname}  Terms: {termdict}")
        mdfmodel.annotate(propobj, termobj)
    return mdfmodel




def mdfAddTerms(mdfmodel, nodename, propname, termdict, logger:logging=None):
    """Adds a CDE Term section to an existing property. Note that this is slightly different from mdfAnnotateTerms which annotates the property.  In essence, this only matters when the MDF is saved to a YAML file.  With Annotation the Terms are visible with the Properties, with mdfAddTerms, they're not

    :param mdfmodel: An MDF model object to which terms will be added
    :type mdfmodel: MDF model object
    :param propname: The name of the property to add Enums
    :type propename: String
    :param termdict: A dictionary containing the information for the CDE. {'handle': property name, 'value':cde name, 'origin_version': cde version, 'origin_name': Source of the CDE, 'origin_id':cde idenfier, 'origin_definition': CDE Definition}
    :type termdict: Dictionary
    :param logger: An instantiated Python logging instance.  Defaults to None.
    :type logger: Python logging
    :return: MDF Model with Term added.  Returns original model if the property doesn't exist.
    :rtype: MDF Model object
    """
    
    if (nodename, propname) in list(mdfmodel.props):
        termobj = Term(termdict)
        propobj = mdfmodel.props[(nodename, propname)]
        if propobj.value_domain != 'value_set':
            propobj.value_domain = 'value_set'
        if logger is not None:
            logger.info(f"Adding Node: {nodename}  Prop: {propname}  Terms: {termdict}")
        mdfmodel.add_terms(propobj, termobj)
    return mdfmodel



def mdfAddEdges(mdfmodel, edgelist, logger:logging=None):
    """Adds edges between existing nodes.  Returns the MDF model object
    
    :param mdfmodel: An MDF model object to which terms will be added
    :type mdfmodel: MDF model object
    :param edgelist: A list of dictionary [{'handle': A name forthe edge, 'multiplicity': one-to-one, many-to-one, ect, 'src': the name of the source node, 'dst': the name of the destination node, 'desc': a description of the edge}]
    :type edgelist: List
    :param logger: An instantiated Python logging instance.  Defaults to None.
    :type logger: Python logging
    :return: MDF Model with Edges added.  Returns original model if the nodes doesn't exist.
    :rtype: MDF Model object
    """

    for edge in edgelist:
        if edge['src'] in list(mdfmodel.nodes):
            if edge['dst'] in list(mdfmodel.nodes):
                srcnode = mdfmodel.nodes[edge['src']]
                dstnode = mdfmodel.nodes[edge['dst']]
                edgeinfo = {'handle':edge['handle'], 'multiplicity':edge['multiplicity'], 'src':srcnode, 'dst':dstnode, 'desc': edge['desc']}
                if logger is not None:
                    #logger.info(f"Adding Edge: {'handle':edge['handle'], 'multiplicity':edge['multiplicity'], 'src':srcnode, 'dst':dstnode, 'desc': edge['desc']}")
                    logger.info(f"Adding Edge Handle: {edge['handle']}, Multiplicity: {edge['multiplicity']} Source: {edge['src']} Dest: {edge['dst']} Description: {edge['desc']}")
                #edgeobj = Edge({'handle':edge['handle'], 'multiplicity':edge['multiplicity'], 'src':srcnode, 'dst':dstnode, 'desc': edge['desc']})
                edgeobj = Edge(edgeinfo)
                mdfmodel.add_edge(edgeobj)
    return mdfmodel




def mdfAddTags(mdfmodel, objecttype, objectkey, tagdict, logger:logging=None):
    """Adds a tag to a node, property, or edge.

    :param mdfmodel: An MDF model object to which tags will be added
    :type mdfmodel: MDF model object
    :param objecttype: The entity to be tagged.  Must be one of 'node', 'property', 'edge'
    :type objecttype: String
    :param objectkey: The key used to find objects in MDF.  For nodes, it would be node name.  For properties it would by (nodename, propname).
    :type objectkey: String or tuple
    :param tagdict: A dictionary wtih the format {'key': key string, 'value': the value for the key}
    :type tagdict: Dictionary
    :param logger: An instantiated Python logging instance.  Defaults to None.
    :type logger: Python logging
    :return: MDF Model with tags added.  Returns original model if the nodes doesn't exist.
    :rtype: MDF Model object
    """

    tagtarget = None
    if objecttype == 'node':
        if objectkey in list(mdfmodel.nodes):
            tagtarget = mdfmodel.nodes[objectkey]
    elif objecttype == 'property':
        if objectkey in list(mdfmodel.props):
            tagtarget = mdfmodel.props[objectkey]
    elif objecttype == 'edge':
        if objectkey in list(mdfmodel.edges):
            tagtarget = mdfmodel.edges[objectkey]
    tagobj = Tag(tagdict)
    tagtarget.tags[tagobj.key] = tagobj
    if logger is not None:
        logger.info(f"Tag Target: {objectkey} Tag Info: {tagdict}")
    return mdfmodel




def mdfBuildLoadSheets(mdf, reverse=False, typecolumn=False, logger:logging=None):
    """Uses an MDF model to build a complete set of load sheets suitable for use in the Submission Portal.  Returns a dictionary of dataframes with the node as the key.
    NOTE: The foreign key (node.property) field will be added to the loadsheet for the node identified as the src for the edge.

    :param mdf: MDF Model Object
    :type mdf: Dictionary.  Keys are nodes, values are dataframes that can be printed to CSV and used as load sheets
    :param reverse: Put the node.property filed in the DST node inseatd of the SRC node.
    :type reverse: Boolean, default Fase (linking field put in SRC node.  Set to True to put linking field in DST node)
    :param typecolumn: Adds the 'type' column to the loadsheets
    :type typecolumn: Boolean, default False.  Set to True to add type column.
    :param logger: An instantiated Python logging instance.  Defaults to None.
    :type logger: Python logging
    :return: A dictionary with the node names as key and a pandas dataframe version of the loadsheet as the value
    :rtype: Dictionary fo dataframe
    """

    loadsheets = {}
    nodes = mdf.nodes
    for node in nodes:
        nodeprops = mdf.nodes[node].props
        nodelist = []
        for prop in nodeprops:
            if 'Template' in mdf.props[(node, prop)].tags:
                # Remove any property that is set to 'Template: No'
                if mdf.props[(node,prop)].tags['Template'].get_attr_dict()['value'] != 'No':
                    nodelist.append(prop)
            else:
                nodelist.append(prop)
        # Now need to add the relationship columns.  There are usually expressed as node.property
        if reverse:
            srcedges = mdf.edges_by_dst(mdf.nodes[node])
        else:
            srcedges = mdf.edges_by_src(mdf.nodes[node])
        for srcedge in srcedges:
            # Need to find the destination node:
            if reverse:
                dstnode = srcedge.src.handle
            else:
                dstnode = srcedge.dst.handle
            #Now get the properties for that node
            dstprops = mdf.nodes[dstnode].props
            reqlist = []
            for dstprop in dstprops:
                # Relationship columns are based on key columns in the dst node
                if 'is_key' in mdf.props[(dstnode, dstprop)].get_attr_dict():
                    if mdf.props[(dstnode, dstprop)].get_attr_dict()['is_key'] == 'True':
                        reqlist.append(f"{dstnode}.{dstprop}")
            if len(reqlist) > 0:
                for entry in reqlist:
                    nodelist.insert(0, entry)
            
        if typecolumn:
            nodelist.insert(0, 'type')

        load_df = pd.DataFrame(columns=nodelist)
        if typecolumn:
            load_df.loc[0,'type'] = node
        if logger is not None:
            logger.info(f"Creating load sheet for node: {node}")
        loadsheets[node] = load_df
    return loadsheets



def mdfWriteModelFiles(mdf, sectionlist, writedir, filenamedict=None, logger:logging=None):
    """
    Writes out an mdf model object to one or more YAML files.  Does some sorting to get the YAML in proper order (Handle/Version/Nodes/Properties)

    :param mdf: MDF Model Object
    :type mdf: MDF model
    :param sectionlist: A list of the sections that should be printed.  Allowed value are Model, PropDefinitions, Terms, Relationships.
    :type sectionlist: List
    :param writedir: The direcotory to write the MDF files into
    :type writedir: String
    :param filenamedict: A dictionary of {'model': <full path filename>}
    :type filenamedict: Python dictionary
    """

    tempdict = MDFWriter(mdf).mdf
    mdfdict = {}
    allowedsectionlist = ['Handle', 'Version', 'Nodes', 'Relationships', 'PropDefinitions', 'Terms']

    #Sorts keys for order in yaml
    for entry in allowedsectionlist:
        if entry in tempdict.keys():
            mdfdict[entry] = tempdict[entry]
    for key in tempdict.keys():
        if key not in allowedsectionlist:
            mdfdict[key] = tempdict[key]

    if len(sectionlist) > 1:
        for section in sectionlist:
            if section in allowedsectionlist:
                if section != 'Model':
                    if filenamedict is not None:
                        if section.lower() in filenamedict:
                            filename = f"{writedir}{filenamedict[section.lower()]}"
                        else:
                            filename = f"{writedir}{mdf.handle}-model-{section.lower()}.yml"
                    else:
                        filename = f"{writedir}{mdf.handle}-model-{section.lower()}.yml"
                    printnode = {}
                    printnode[section] = mdfdict.pop(section, None)
                    logger.info(f"Writing file: {filename}")
                    writeYAML(filename=filename, jsonobj=printnode)
    #Now write out whatever is left.  If Model is only section, it all gets printed
    if filenamedict is not None:
        filename = f"{writedir}{filenamedict['model']}"
    else:
        filename = f"{writedir}{mdf.handle}-model.yml"
    logger.info(f"Writing file: {filename}")
    writeYAML(filename=filename, jsonobj=mdfdict)



def mdfGetEnumInfo(mdf, nodename, propname):
    """
    Returns the information from the Enum section of a property, if there is one.  This does NOT return any EDP permissible values.
    
    :param mdf: MDF Model Object
    :type mdf: MDF model
    :param nodename: The handle of the node for the requested property
    :type nodename: String
    :param propname: The handle of the property to be checked for an Enum section
    :type propname: String
    :return: A dictionary of the Enum section
    :rtype: Python dicitonary or None
    """
    
    propobj = mdf.props[(nodename, propname)]
    if propobj.value_set is None:
        return None
    else:
        final = []
        for key, value in propobj.value_set.edp_terms.items():
            final.append({key:value.get_attr_dict()})
        return final


def mdfGetTermInfo(mdf, nodename, propname):
    """
    Returns the information from the Term section of a property, if there is one.  
    
    :param mdf: MDF Model Object
    :type mdf: MDF model
    :param nodename: The handle of the node for the requested property
    :type nodename: String
    :param propname: The handle of the property to be checked for a Term section
    :type propname: String
    :return: A dictionary of the Term section
    :rtype: Python dicitonary or None
    """
    propobj = mdf.props[(nodename, propname)]
    if propobj.concept is None:
        return None
    else:
        final = []
        for key, value in propobj.concept.terms.items():
            final.append({key:value.get_attr_dict()})
        return final


def buildLogger(appName=None, logPrefix=None, fileHandler=None,loggerName=None, logLevel='debug', gmtime=True, formatString=None, logDir=None, timestampformat=None, qtWidget=None):
    """ Sets up a logger for writing log files.  Optionally can add a handler for PyQt6 applications
    :param appName: Application name used in the log line
    :type appName: String
    :param logPrefix: Prefix assigned to the file name, defaults to 'crdclib'
    :type logPrefix: String
    :param fileHandler: Name for the file handler, used to share access to the logger. Defaults to 'file_handler'
    :param loggerName: Name for the logger itself.  Also used to access the loger.  Defaults to 'CRDCLIBLOGGER'
    :type loggerName: String
    :param loglevel: The level of logging.  Allowed values are 'motset', 'debug', 'info', 'warning', 'error', 'critical'.  Default is 'debug'
    :type loglevel: String
    :param gmtime: Use gmtime instead of local time.  Defaults to true.
    :type gmtime: Boolean
    :param formatString: Formatter string for logging.  Default is '<14>1 %(asctime)s.%(msecs)03dZ - {app_name} %(process)d - - %(levelname)s: (%(name)s) %(message)s'
    :type formatString: String
    :param logDir:  The directory to write the log files.  Defaults to a 'tmp' directory under the current run directory.
    :type logDir: String
    :param timestampformat: The format for the timestamp.  Defaults to '%Y-%m-%dT%H%M%S'
    :type timestampformst: String
    :param qtWidget: The name of the PyQT6 QPlainTextEdit widget that will recieve the log entires.  Currently doesn't support any other widgets.  Default is None, which disables Qt output.
    :type qtWidget: String
    :return: An instantiated logger
    :rtype: Python logger
    
    """
    
    loglevels = {
        'notset': logging.NOTSET,
        'debug': logging.DEBUG,
        'info': logging.INFO,
        'warning': logging.WARNING,
        'error': logging.ERROR,
        'critical': logging.CRITICAL
    }
    if appName is None:
        #APP_NAME = 'APP_NAME'
        appName = 'crdclib'
    #else:
    #    APP_NAME = appName
    if logPrefix is None:
        #LOG_PREFIX = 'CRDCLIB_LOG_FILE_PREFIX'
        logPrefix = 'crdclib'
    #else:
    #    LOG_PREFIX = logPrefix
    if fileHandler is None:
        #FILE_HANDLER = "file-handler"
        fileHandler = 'file-handler'
    #else:
    #    FILE_HANDLER = fileHandler
    if loggerName is None:
        loggerName = 'CRDCLIBLOGGER'
        
    if timestampformat is None:
        timestampformat = '%Y-%m-%dT%H%M%S'
        
    #app_name = os.environ.get(APP_NAME, '-')
    
    
    logger = logging.getLogger(loggerName)
    logger.setLevel(loglevels[logLevel])
    
    if formatString is None:
        formatter = logging.Formatter(f'<14>1 %(asctime)s.%(msecs)03dZ - {appName} %(process)d - - %(levelname)s: (%(name)s) %(message)s',"%Y-%m-%dT%H:%M:%S")
    else:
        formatter = logging.Formatter(formatString,"%Y-%m-%dT%H:%M:%S")
    
    if gmtime:
        formatter.converter = time.gmtime
    
    #File log handler
    if logDir is None:
        log_folder = 'tmp'
    else:
        log_folder = logDir

    if not os.path.isdir(log_folder):
        os.makedirs(log_folder, exist_ok=True)
    #log_file_prefix = os.environ.get(LOG_PREFIX, 'crdclib')
    timestamp = datetime.now().strftime(timestampformat)
    #log_file = os.path.join(log_folder, f'{log_file_prefix}-{timestamp}.log')
    log_file = os.path.join(log_folder, f'{logPrefix}-{timestamp}.log')
    
    file_handler = logging.FileHandler(log_file)
    #file_handler.name = FILE_HANDLER
    file_handler.name = fileHandler
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    # Optional Qt logging
    if qtWidget is not None:
        from PyQt6.QtWidgets import QPlainTextEdit
        from PyQt6.QtCore import QObject, pyqtSignal
        
        class logSignalEmitter(QObject):
            theLog = pyqtSignal(str)
    
        #Log handler for QTWidget
        class qtWidgetLogHandler(logging.Handler):
            def __init__(self, widget:QPlainTextEdit):
                super().__init__()
                self.widget = widget
                self.emitter = logSignalEmitter()
                self.emitter.theLog.connect(self.widget.appendPlainText)
            
            def emit(self, record):
                msg = self.format(record)
                self.emitter.theLog.emit(msg)
                
        widget_handler = qtWidgetLogHandler(qtWidget)
        widget_handler.setFormatter(formatter)
        logger.addHandler(widget_handler)
    
    return logger
    
    
   