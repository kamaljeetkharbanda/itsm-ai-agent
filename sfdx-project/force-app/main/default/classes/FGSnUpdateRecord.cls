/**
 * Fleet Guardian — ServiceNow MCP action: update_record
 */
public with sharing class FGSnUpdateRecord {

    private static final String NAMED_CREDENTIAL = 'SERVICENOW_MCP';

    public class Request {
        @InvocableVariable(label='Table Name' required=true)
        public String tableName;
        @InvocableVariable(label='Sys ID' description='ServiceNow sys_id of the record to update' required=true)
        public String sysId;
        @InvocableVariable(label='Fields JSON' description='JSON object of fields to update e.g. {"state":"6","close_notes":"resolved"}' required=true)
        public String fieldsJson;
    }

    public class Response {
        @InvocableVariable(label='Updated Record JSON')
        public String recordJson;
        @InvocableVariable(label='Success')
        public Boolean success;
        @InvocableVariable(label='Error')
        public String errorMessage;
    }

    @InvocableMethod(
        label='Update ServiceNow Record'
        description='Updates fields on an existing ServiceNow record. Used for status changes, reassignments, closing tickets.'
        category='Fleet Guardian'
    )
    public static List<Response> invoke(List<Request> requests) {
        List<Response> responses = new List<Response>();
        for (Request req : requests) {
            Response resp = new Response();
            try {
                Map<String, Object> fieldsMap;
                try {
                    fieldsMap = (Map<String, Object>) JSON.deserializeUntyped(req.fieldsJson);
                } catch (Exception parseErr) {
                    throw new McpJsonRpcClient.McpException(
                        'Fields JSON is not a valid JSON object: ' + req.fieldsJson
                    );
                }

                Map<String, Object> result = McpJsonRpcClient.callTool(
                    NAMED_CREDENTIAL,
                    'update_record',
                    new Map<String, Object>{
                        'table_name' => req.tableName,
                        'sys_id' => req.sysId,
                        'data' => fieldsMap
                    }
                );

                resp.recordJson = McpJsonRpcClient.resultAsJson(result);
                resp.success = true;
            } catch (Exception e) {
                resp.success = false;
                resp.errorMessage = e.getMessage();
                resp.recordJson = '{}';
            }
            responses.add(resp);
        }
        return responses;
    }
}
