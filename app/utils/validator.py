import json
import re
import requests
from cerberus import Validator


class ValidationError(Exception):
    """Custom exception for validation errors."""
    pass

class CustomValidator(Validator):
    def _validate_is_ingram_email(self, is_ingram_email, field, value):
        """ {'type': 'boolean'} """
        if is_ingram_email and value:
            domain = value.split('@')[-1].lower()
            if domain != "ingrammicro.com":
                self._error(field, "must be an @ingrammicro.com email")

    def _validate_is_valid_team(self, is_valid_team, field, value):
        """ {'type': 'boolean'} """
        if is_valid_team and not re.match(r'^[A-Za-z0-9-]+$', value):
            self._error(field, "must only contain letters, numbers, dashes")
        elif is_valid_team and value.endswith('_'):
            self._error(field, "must not end with underscore")

# Schema definition
METADATA_SCHEMA = {
    "service-name": {"type": "string", "required": True, "empty": False},
    "team": {
        "type": "string", "required": True, "empty": False,
        "is_valid_team": True
    },
    "service-support-tier": {
        "type": "integer", "required": True,
        "min": 1, "max": 5,"coerce": int
    },
    "application-name": {"type": "string", "required": True, "empty": False},
    "contacts": {
        "type": "list", "required": True, "minlength": 1,
        "schema": {
            "type": "dict",
            "schema": {
                "contact": {
                    "type": "string", "required": True, "empty": False,
                    "is_ingram_email": True
                }
            }
        }
    }
}

def validate_metadata_fields(metadata_content):
    validator = CustomValidator(METADATA_SCHEMA)

    for idx, item in enumerate(metadata_content):
        if not validator.validate(item):
            error_messages = []
            for field, field_errors in validator.errors.items():
                for error in field_errors:
                    error_messages.append(f"Validation [Entry {idx + 1}]: {field}: {error}")
            raise ValidationError("\n".join(error_messages))


def check_resource_exists(resource_type, name, headers):   
    """Check if resource exists in PagerDuty"""
    url = f"https://api.pagerduty.com/{resource_type}?query={name}"
    resp = requests.get(url, headers=headers)
    resp.raise_for_status()
    resources = resp.json().get(resource_type, [])
    
    for res in resources:
        if res['name'] == name:
            return res['id']
    return None


def validate_metadata(metadata_env: str, pagerduty_token: str):
    if not metadata_env:
        raise ValidationError("Environment: The METADATA environment variable is missing or empty.")
    
    if not pagerduty_token:
        raise ValidationError("Environment: The PAGERDUTY_TOKEN environment variable is missing or empty.")

    try:
        metadata_content = json.loads(metadata_env)
    except json.JSONDecodeError as e:
        raise ValidationError(f"Validation: Failed to parse METADATA: {e}")

    if isinstance(metadata_content, dict):
        metadata_content = [metadata_content]

    first_entry = metadata_content[0]
    team_name = first_entry.get("team") or first_entry.get("service-dev-team")

    if not team_name:
        raise ValidationError("Validation: 'team' must be provided in metadata.json")

    HEADERS = {
        'Authorization': f'Token token={pagerduty_token}',
        'Content-Type': 'application/json',
        'Accept': 'application/vnd.pagerduty+json;version=2'
    }

    team_id = check_resource_exists("teams", team_name, HEADERS)
    if not team_id:
        raise ValidationError(f"PagerDuty: Team '{team_name}' not found.")
    
    validator = CustomValidator(METADATA_SCHEMA, allow_unknown=True)

    for idx, item in enumerate(metadata_content):
        if not validator.validate(item):
            error_messages = []
            for field, field_errors in validator.errors.items():
                for error in field_errors:
                    error_messages.append(f"Validation [Entry {idx + 1}]: {field}: {error}")
            raise ValidationError("\n".join(error_messages))
        
    return metadata_content
