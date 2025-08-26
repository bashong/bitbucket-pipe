def generate_pagerduty_service_definitions(metadata):
    
    metadata['team'] = metadata.get('team', metadata.get('service-dev-team','')).lower()
    metadata['service-name'] = metadata.get("service_name", metadata.get("service-name", metadata.get("service", ""))).lower()

    pagerduty = metadata.get("pagerduty_service", {})
    auto_pause = pagerduty.get("auto_pause_notifications_parameters", {})
    incident_rule = pagerduty.get("incident_urgency_rule", {})
    scheduled_actions = pagerduty.get("scheduled_actions", {})
    support_hours = pagerduty.get("support_hours", {})
        
    transformed_service = [{
        "team": metadata.get("team", ""),
        "name": metadata.get("service_name", metadata.get("service-name", "")),
        "description": metadata.get("service_comment", ""),
        "auto_resolve_timeout": 14400,
        "acknowledgement_timeout": pagerduty.get("acknowledgement_timeout", 600),
        # "alert_creation": pagerduty.get("alert_creation", ""),
        
        # # Extract auto_pause_notifications_parameters
        "auto_pause": pagerduty.get("auto_pause_notifications_parameters", [{}])[0],
        "auto_pause_notifications_parameters": {
            "enabled": auto_pause.get("enabled", True),
            "timeout": auto_pause.get("timeout", 300)
        },
        
        # # Extract incident_urgency_rule
        # "incident_rule": pagerduty.get("incident_urgency_rule", [{}])[0],
        # "incident_urgency_rule":{
        #     "type": incident_rule.get("type", ""),
        #     "during_support_hours": incident_rule.get("during_support_hours", [{}])[0],
        #     "outside_support_hours": incident_rule.get("outside_support_hours", [{}])[0],
        # },
        # "support_hours": {
        #     "type": scheduled_actions.get("type", ""),
        #     "time_zone": support_hours.get("time_zone", ""),
        #     "start_time": support_hours.get("start_time", ""),
        #     "end_time": support_hours.get("end_time", ""),
        #     "days_of_week": support_hours.get("days_of_week", [])
        # },
        # "scheduled_actions": {
        #     "type": scheduled_actions.get("scheduled_actions", [{}])[0].get("type", ""),
        #     "to_urgency": scheduled_actions.get("scheduled_actions", [{}])[0].get("to_urgency", ""),
        #     "at": scheduled_actions.get("scheduled_actions", [{}])[0].get("at", [{}])[0]
        # }
    }]
    return transformed_service

# Datadog Components
def generate_service_definition(metadata):
    
    contacts = metadata.get("contacts", [])
    metadata['team'] = metadata.get('team', metadata.get('service-dev-team','')).lower()
    metadata['service-name'] = metadata.get("service_name", metadata.get("service-name", metadata.get("service", ""))).lower()
    
    return [
        {
            "schema-version": metadata.get("schema-version", "v2.2").lower(),
            "dd-service": metadata.get("service-name"),
            "team": metadata.get("team", ""),
            "type": metadata.get("type", "web"),
            "application": metadata.get("application-name", ""),
            "tier": metadata.get("service-support-tier", ""),
            "contacts": [
                {
                    "name": contact.get("name", ""),
                    "type": contact.get("type", ""),
                    "contact": contact.get("contact", metadata.get('service-support-distribution-list',''))
                }
                for contact in contacts
            ],
            "repos": [
                {
                    "name": metadata.get("service-name", ""),
                    "provider": "bitbucket",
                    "url": f"https://bitbucket.org/imonline/{metadata.get('service-name', '')}/src/master"
                }
            ],
            "docs": [
                {
                    "name": metadata.get("service-name", ""),
                    "provider": "wiki",
                    "url": f"https://bitbucket.org/imonline/{metadata.get('service-name', '')}/src/master/README.md"
                }
            ],
            "tags": [
                f"team:{metadata.get('team', '')}",
                f"service_name:{metadata.get('service-name', '')}"
            ]
        }
    ]

def generate_monitor_definitions(metadata, env="production"):

    metadata['team'] = metadata.get('team', metadata.get('service-dev-team','')).lower()
    metadata['service-name'] = metadata.get("service_name", metadata.get("service-name", metadata.get("service", ""))).lower()

    # Set default values if not present
    latency_anomaly = metadata.get('monitors', {}).get('latency_anomaly', 1)
    latency_threshold = metadata.get('monitors', {}).get('latency_threshold', 40)
    error_anomaly = metadata.get('monitors', {}).get('error_anomaly', 0.8)
    error_threshold = metadata.get('monitors', {}).get('error_threshold', 50)
    service_operation = metadata.get('service-operation', 'aspnet_core.request')
    
    

    monitor_definitions = {
        "latency_anomaly": {
            "description": "anomalous latency",
            "query": (
                "avg(last_4h):anomalies(\n"
                f"   default_zero(p75:trace.{service_operation}{{\n"
                f"      (env:{env}) AND service:{metadata['service-name']} AND \n"
                "       NOT (resource_name:*swagger/index.html OR resource_name:*swagger/v1/swagger.json OR resource_name:options*)\n"
                "   } by {service,env}.as_count())\n"
                "   , 'agile', 4, direction='above', interval=60\n"
                "   , alert_window='last_15m', seasonality='weekly'\n"
                f") >= {latency_anomaly}"
            ),
            "t_critical": latency_anomaly,
            "t_critical_recovery": 0
        },
        "latency_threshold": {
            "description": "high latency",
            "query": (
                "percentile(last_15m):\n"
                f"default_zero(p75:trace.{service_operation}{{\n"
                f" (env:{env}) AND service:{metadata['service-name']} AND \n"
                "  NOT (resource_name:*swagger/index.html OR resource_name:*swagger/v1/swagger.json OR resource_name:options*)\n"
                "} by {service,env})\n"
                f"> {latency_threshold}"
            ),
            "t_critical": latency_threshold
        },
        "error_anomaly": {
            "description": "anomalous error rate",
            "query": (
                    "avg(last_4h):anomalies(\n"
                    f"    default_zero(sum:trace.{service_operation}.errors.by_http_status{{\n"
                    f"   (env:{env}) AND service:{metadata['service-name']} AND  \n"
                    "        (http.status_class:4xx OR http.status_class:5xx) AND \n"
                    "        NOT (resource_name:*swagger/index.html OR resource_name:*swagger/v1/swagger.json OR resource_name:options*)\n"
                    "    } by {service,env}.as_rate())\n"
                    "    , 'agile', 4, direction='above', interval=60\n"
                    "    , alert_window='last_15m', seasonality='weekly'\n"
                    "    , count_default_zero='true', timezone='utc'\n"
                    f"    ) >= {error_anomaly}"
                ),
            "t_critical": error_anomaly,
            "t_critical_recovery": 0
        },
        "error_threshold": {
            "description": "high error rate",
            "query": (
                "sum(last_15m):(\n"
                f"        default_zero(sum:trace.{service_operation}.errors{{\n"
                f"          (env:{env}) AND service:{metadata['service-name']} AND \n"
                "           NOT (resource_name:*swagger/index.html OR resource_name:*swagger/v1/swagger.json OR     resource_name:options*)"
                "        } by {service,env}.as_count())\n"
                "    )\n"
                "    /\n"
                "    (\n"
                f"        default_zero(sum:trace.{service_operation}.hits{{\n"
                f"           (env:{env}) AND service:{metadata['service-name']} AND \n"
                "            NOT (resource_name:*swagger/index.html OR resource_name:*swagger/v1/swagger.json OR     resource_name:options*)"
                "            } by {service,env}.as_count())\n"
                f") * 100 > {error_threshold}"
            ),
            "t_critical": error_threshold
        }
    }

    # Generate Datadog monitors
    return [
        {
            "name": f"{metadata['team']}: {metadata['service-name']} has {monitor_data['description']} in {env}",
            "type": "query alert",
            "query": monitor_data['query'],
            "message": f"{metadata['service-name']} has {monitor_data['description']} in {env}\n\n"
                       "The current anomaly rate is: {{value}}%\n\n"
                       "The alert threshold is: {{threshold}}%\n\n"
                       "business_service: XVantage4Customers\n\n"
                       f"@pagerduty-{metadata['team']}-{env}",
            "tags": [
                f"team:{metadata['team']}",
                f"type:std_{monitor_type}",
                f"env:{env}"
            ],
            "options": {
                "thresholds": {
                    "critical": monitor_data.get('t_critical', None),
                    "critical_recovery": monitor_data.get('t_critical_recovery', None)
                },
                "threshold_windows": {
                    "recovery_window": "last_15m" if monitor_data.get('t_critical_recovery') is not None else None,
                    "trigger_window": "last_15m" if monitor_data.get('t_critical_recovery') is not None else None
                }
            },
            "priority": metadata.get('service-support-tier', 2),
            "restricted_roles": [
                "96a1b2b2-d56c-11ec-bcf8-da7ad0900005",
                "c4c39712-fd55-11ec-8bd6-da7ad0900005"
            ]
        }
        for monitor_type, monitor_data in monitor_definitions.items()
    ]

def generate_slo(metadata, env="production"):

    metadata['team'] = metadata.get('team', metadata.get('service-dev-team','')).lower()
    metadata['service-name'] = metadata.get("service_name", metadata.get("service-name", metadata.get("service", ""))).lower()
    service_operation = metadata.get('service-operation', 'aspnet_core.request')
    

    slo_definitions = {
        "metric": {
            "type" : "availability",
            "query": {
                "denominator": (
                    f'count:trace.{service_operation}{{'
                    f"env:{env}* AND service:{metadata['service-name']}*"
                    '} by {service,env}.as_count()'
                    ' + '
                    f'count:trace.{service_operation}{{'
                    f"env:{env}* AND service:{metadata['service-name']}*"
                    '} by {service,env}.as_count()'
                ),
                "numerator": (
                    f'count:trace.{service_operation}{{'
                    f"env:{env}* AND service:{metadata['service-name']}* AND "
                    'error:false'
                    '} by {service,env}.as_count()'
                    ' + '
                    f'count:trace.{service_operation}{{'
                    f"env:{env}* AND service:{metadata['service-name']}* AND "
                    'error:false'
                    '} by {service,env}.as_count()'
                )
            }
            
        },
        "time_slice": {
            "type" : "latency",
            "time_slice": {
                "comparator" : '<=',
                "threshold" : 1.0,
                "query" : {    
                    "formulas" : {
                        "formula" : 'query1 + query2'
                    },
                    "queries" : [
                        {
                            "name" : 'query1',
                            "query" : (
                                f'p75:trace.{service_operation}{{'
                                f"env:{env}* AND service:{metadata['service-name']}*"
                                '} by {service,env}'
                            ),
                            "data_source" : 'metrics',
                        },
                        {
                            "name" : 'query2',
                            "query" : (
                                f'p75:trace.{service_operation}{{'
                                f"env:{env}* AND service:{metadata['service-name']}*"
                                '} by {service,env}'
                            ),
                            "data_source" : 'metrics',
                        }
                    ]
                }
                
            }
        }
    }
    return [
        {
            "name": f"{slo_data.get('type').capitalize()}: {metadata['team']}: {metadata['service-name']}",
            **(
                {"sli_specification": slo_data.get("time_slice")}
                if slo_type == "time_slice"
                else {"query": slo_data.get("query")}
            ),
            "thresholds": [
                {
                    "target" : 99.0,
                    "target_display" : '99.',
                    "warning" : 99.5,
                    "warning_display" : '99.5',
                    "timeframe" : "7d"
                },
                {
                    "target" : 99.0,
                    "target_display" : '99.',
                    "warning" : 99.5,
                    "warning_display" : '99.5',
                    "timeframe" : "30d"
                },
            ],
            "tags": [
                f"team:{metadata['team']}",
                f"type:std_{slo_data.get('type')}",
                f"service:{metadata['service-name']}",
                f"env:{env}"
            ],
            "type": slo_type
        }
        for slo_type, slo_data in slo_definitions.items()
    ]