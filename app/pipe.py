from bitbucket_pipes_toolkit import Pipe, get_logger
from utils.validator import validate_metadata, ValidationError
from utils.terraform_payload import *
import json

logger = get_logger()

schema = {
  'METADATA': {'type': 'string', 'required': True},
  'PAGERDUTY_TOKEN': {'type': 'string', 'required': True},
  'ENVIRONMENT': {'type': 'string', 'required': True, 'allowed': ['production', 'stage']}
}


class MetadataValidation(Pipe):
    def run(self):
        super().run()
        
        metadata = self.get_variable('METADATA')
        pagerduty_token = self.get_variable('PAGERDUTY_TOKEN')
        environment = self.get_variable('ENVIRONMENT')
        
        logger.info('Validating the metadata file...')
        
        try:
            metadata_content = validate_metadata(metadata, pagerduty_token)
            
        except ValidationError as e:
            logger.error(str(e))
            self.fail(message="Metadata validation failed.")
            return
        
        logger.info("Continuing for creating terraform payload.")
        
        services = []
        monitors = []
        slos = []
        pagerduty_services = []

        # **Capture both single and multiple metadata entries**
        if isinstance(metadata_content, dict):
            metadata_content = [metadata_content]
            
        for metadataEntry in metadata_content:
            slos.extend(generate_slo(metadataEntry, environment))
            services.extend(generate_service_definition(metadataEntry))
            monitors.extend(generate_monitor_definitions(metadataEntry, environment))
            pagerduty_services.extend(generate_pagerduty_service_definitions(metadataEntry))

        output_data = {
            "services": services,
            "monitors": monitors,
            "slos": slos,
            "pagerduty_services": pagerduty_services
        }
        
        output_data_str = {key: json.dumps(value) for key, value in output_data.items()}
        
        with open("terraform_resources.json", "w") as f:
            json.dump(output_data_str, f)
            
        self.success(message="Successfully validated and created terraform resources!")
        
if __name__ == '__main__':
    pipe = MetadataValidation(pipe_metadata='pipe.yml', schema=schema)
    logger.info('Executing the pipe...')
    pipe.run()
