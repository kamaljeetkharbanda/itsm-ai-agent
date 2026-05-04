/**
 * Fleet Guardian — ServiceNow MCP action: create_incident
 *
 * Main write-path for the ITSM Operations and Escalation & Guardrails
 * subagents. Priority and assignment_group come from the agent's
 * risk-band policy.
 */
public with sharing class FGSnCreateIncident {

    private static final String NAMED_CREDENTIAL = 'SERVICENOW_MCP';

    public class Request {
        @InvocableVariable(label='Short Description' description='One-line summary of the incident' required=true)
        public String shortDescription;
        @InvocableVariable(label='Description' description='Full incident description with reproduction steps and context' required=true)
        public String description;
        @InvocableVariable(label='Priority' description='1 (Critical), 2 (High), 3 (Moderate), 4 (Low), 5 (Planning). Default 3.' required=false)
        public String priority;
        @InvocableVariable(label='Assignment Group' description='ServiceNow assignment group e.g. IT-Hardware-Replacement, Security-IR' required=false)
        public String assignmentGroup;
        @InvocableVariable(label='Caller Email' description='Email of the user reporting the incident' required=false)
        public String callerEmail;
        @InvocableVariable(label='Category' description='Incident category. Default Hardware.' required=false)
        public String category;
        @InvocableVariable(label='CMDB CI' description='Optional configuration item (device_id) the incident is about' required=false)
        public String cmdbCi;
    }

    public class Response {
        @InvocableVariable(label='Incident JSON')
        public String incidentJson;
        @InvocableVariable(label='Incident Number' description='Friendly incident number e.g. INC0010234')
        public String incidentNumber;
        @InvocableVariable(label='Sys ID')
        public String sysId;
        @InvocableVariable(label='Success')
        public Boolean success;
        @InvocableVariable(label='Error')
        public String errorMessage;
    }

    @InvocableMethod(
        label='Create ServiceNow Incident'
        description='Creates a ServiceNow incident with priority/assignment based on Fleet Guardian risk-band policy.'
        category='Fleet Guardian'
    )
    public static List<Response> invoke(List<Request> requests) {
        List<Response> responses = new List<Response>();
        for (Request req : requests) {
            Response resp = new Response();
            try {
                Map<String, Object> args = new Map<String, Object>{
                    'short_description' => req.shortDescription,
                    'description' => req.description
                };
                if (String.isNotBlank(req.priority)) args.put('priority', req.priority);
                if (String.isNotBlank(req.assignmentGroup)) args.put('assignment_group', req.assignmentGroup);
                if (String.isNotBlank(req.callerEmail)) args.put('caller_id', req.callerEmail);
                args.put('category', String.isNotBlank(req.category) ? req.category : 'Hardware');
                if (String.isNotBlank(req.cmdbCi)) args.put('cmdb_ci', req.cmdbCi);

                Map<String, Object> result = McpJsonRpcClient.callTool(
                    NAMED_CREDENTIAL,
                    'create_record',
                    args
                );

                resp.incidentJson = McpJsonRpcClient.resultAsJson(result);
                resp.incidentNumber = McpJsonRpcClient.getString(result, 'number');
                resp.sysId = McpJsonRpcClient.getString(result, 'sys_id');
                resp.success = true;
            } catch (Exception e) {
                resp.success = false;
                resp.errorMessage = e.getMessage();
                resp.incidentJson = '{}';
            }
            responses.add(resp);
        }
        return responses;
    }
}
