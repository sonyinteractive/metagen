import os, json
from enum import Enum
import requests
from jira import JIRA
from jira.exceptions import JIRAError

from Core import settings, utils


class DBCacheKeys(Enum):
	Service=0
	Token=1
	URL=2


class DBService(Enum):
	Jira = 0


# Active Connection Details - Once set, any file can use it by importing this file
db = None
service = DBService.Jira
token = ''
url = ''

def InitializeFromCache() -> tuple[bool, str]:
	""" 
	Load the cached connection settings if available and initialize the connection. Return whether the connection was successfully
	made and the error message if applicable 
	"""
	global service
	global token
	global url

	if os.path.exists(settings.db_cache_file):
		with open(settings.db_cache_file, 'r') as db_cache:
			cache_connection = json.load(db_cache)
			service = DBService[cache_connection[DBCacheKeys.Service.name]]
			token = cache_connection[DBCacheKeys.Token.name]
			url = cache_connection[DBCacheKeys.URL.name]
			
			return InitializeConnection(service, token, url)
	else:
		return (False, "Cached connection not found")

def SaveToCache() -> tuple[bool, str]:
	""" 
	Save the connection details to the cache. Returns whether the cache was successfully written to
	"""
	global service
	global token
	global url

	# Write out the settings to a cache so they can be loaded when relaunching
	db_data = {
		DBCacheKeys.Service.name: service.name,
		DBCacheKeys.Token.name: token,
		DBCacheKeys.URL.name: url, 
	}
	
	try:
		with open(settings.db_cache_file, 'w') as db_cache:
			json.dump(db_data, db_cache, indent=4)
			return (True, '')
	except Exception as e:
		return (False, e)


def InitializeConnection(db_service: DBService, db_token: str, db_url: str) -> tuple[bool, str]:
	""" 
	Instantiates the DB service using the provided values. Returns whether the service was 
	properly instantiated and connected to
	"""
	global db
	global service
	global token
	global url

	db_obj = None
	if db_service == DBService.Jira:
		db_obj = JiraConnection()
	
	# Update the stored settings regardless if they're actually usable
	service = db_service
	token = db_token
	url = db_url

	# Attempt the connection, and return the result
	result = db_obj.InitializeConnection(db_token, db_url)
	if result[0]:
		db = db_obj
		return (True, '')
	else:
		return (False, result[1])
		

def TestConnection(db_service: DBService, db_token: str, db_url: str) -> tuple[bool, str]:
	""" Attempt a quick connection to the target database service, and return whether the connection succeeded """
	if db_service == DBService.Jira:
		return JiraConnection.TestConnection(db_token, db_url)


class DatabaseConnection():

	def InitializeConnection(token: str, url: str) -> tuple[bool, str]:
		""" 
		Attempts to establish a connection to the database service using the provided details. Once set, 
		all future operations made with this object will use this connection. Return whether the connection 
		was successfully establish 
		"""
		return (False, "'InitializeConnection' not overriden in connection subclass")

	@staticmethod
	def TestConnection() -> tuple [bool, str]:
		""" Attempt to make a connection to the database service using the provided details, but don't
		set anything locally. Return whether the connection was successfully establish """
		return (False, "'TestConnection' not overriden in connection subclass")
		
	def GetTitleData(id: str):
		""" 
		Fetches the title details for the issue associated to the provided identifier, Returns the fetched data,
		or if the request fails, the error is returned instead
		"""
		pass


class JiraConnection(DatabaseConnection):
	def __init__(self):
		super().__init__()
		self.jira = None

	@staticmethod
	def TestConnection(token: str, url: str) -> tuple[bool, str]:
		try:
			requests.head(url, timeout=5)  # Ensure we can reach the URL at all
			JIRA(server=url, token_auth=token)
			return (True, '')
		except JIRAError as e:
			#@TODO: Parse error for the reasoning
			return (False, e)
		except Exception as e:
			return (False, e)

	def InitializeConnection(self, token: str, url: str) -> tuple[bool, str]:
		try:
			requests.head(url, timeout=5)  # Ensure we can reach the URL at all
			jira = JIRA(server=url, token_auth=token)
			self.jira = jira
			return (True, '')
		except JIRAError as e:
			#@TODO: Parse error for the reasoning
			return (False, e)
		except Exception as e:
			return (False, e)
		
	def GetTitleData(self, id: str) -> tuple[bool, dict]:
		""" 
		Uses the JIRA API to download a set amount of information from an issue that matches the provided ID. The exact
		fields downloaded is defined in the db schema file 

		Returns (was_successful, data)
		"""
		# The JIRA API has no way of reliably knowing what data is returned to expect for a given field, which
		# means we have to analyze the result in order to deduce it.
		try:
			issue = self.jira.issue(id)
			issue_data = {}
			
			with open(settings.db_schema_file, 'r') as dbs_file:
				# Load the schema file which (should) outline what fields to look up
				schema = json.load(dbs_file)
				for id, name in schema.items():
					# Depending on the data type of the field, JIRA will return either the value (for simple input boxes), 
					# a list of values, or a nested dict containing additional fields
					field_data = issue.raw['fields'][id]
					
					if type(field_data) == dict:
						# Basic Checkbox or Radio Button Field - API returns a dict with a 'value' key
						issue_data[name] = field_data['value']
					
					elif type(field_data) == list:
						if len(field_data) <= 0:
							# Basic String Field - API returns a String (No contents, but still valid)
							issue_data[name] = field_data
						
						elif type(field_data[0]) == dict:
							if "name" in field_data[0] and "emailAddress" in field_data[0]:
								# User List Field - API returns a list of user dicts
								users = []
								for child_dict in field_data:
									users.append({
										"name": child_dict['name'], 
										"displayName": child_dict['displayName'], 
										"emailAddress": child_dict['emailAddress']
									})
								issue_data[name] = users

							elif "rank" in field_data[0] and "isHeader" in field_data[0]:
								# Checklist field - API returns a list of dicts
								checklist_items = []
								active_section = ''
								for child_dict in field_data:
									if child_dict['isHeader']:
											active_section = child_dict['name']
									else:
										if active_section:
											checklist_items.append({'name': child_dict['name'], 'checked': child_dict['checked'], 'section': active_section})
										else:
											checklist_items.append({'name': child_dict['name'], 'checked': child_dict['checked']})

								issue_data[name] = checklist_items

							elif "value" in field_data[0]:
								# Multi-Checkbox or Radio Button field - API returns a list of dicts
								nested_values = []
								for child_dict in field_data:
									nested_values.append(child_dict['value'])
								issue_data[name] = ', '.join(nested_values)

							else:
								print("Unknown Supported Type - Please raise to the developer to add support", field_data[0])
						else:
							# Basic List Field - API returns a list of values)
							issue_data[name] = ', '.join(field_data)
					else:
						# Basic String Field - API returns a String
						issue_data[name] = field_data
			
			return (True, issue_data)
		
		except Exception as e:
			return (False, {"error": e})