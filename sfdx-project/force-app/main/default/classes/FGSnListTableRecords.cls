/**
 * Fleet Guardian — ServiceNow MCP action: list_table_records
 */
public with sharing class FGSnListTableRecords {

    private static final String NAMED_CREDENTIAL = 'SERVICENOW_MCP';

    public class Request {
        @InvocableVariable(label='Table Name' description='ServiceNow table e.g. incident, problem, change_request, sys_user' required=true)
        public String tableName;
        @InvocableVariable(label='Query' description='ServiceNow encoded query e.g. active=true^priority=1' required=false)
        public String query;
        @InvocableVariable(label='Limit' description='Max records to return. Default 10.' required=false)
        public Integer queryLimit;
    }

    public class Response {
        @InvocableVariable(label='Records JSON')
        public String recordsJson;
        @InvocableVariable(label='Record Count')
        public Integer recordCount;
        @InvocableVariable(label='Success')
        public Boolean success;
        @InvocableVariable(label='Error')
        public String errorMessage;
    }

    @InvocableMethod(
        label='List ServiceNow Table Records'
        description='Read records from any ServiceNow table. Used for incident lookups, user lookups, problem queries.'
        category='Fleet Guardian'
    )
    public static List<Response> invoke(List<Request> requests) {
        List<Response> responses = new List<Response>();
        for (Request req : requests) {
            Response resp = new Response();
            try {
                Map<String, Object> args = new Map<String, Object>{
                    'table_name' => req.tableName
                };
                if (String.isNotBlank(req.query)) args.put('query', req.query);
                args.put('limit', req.queryLimit == null ? 10 : req.queryLimit);

                Map<String, Object> result = McpJsonRpcClient.callTool(
                    NAMED_CREDENTIAL,
                    'list_records',
                    args
                );

                resp.recordsJson = McpJsonRpcClient.resultAsJson(result);
                resp.recordCount = countList(result, 'records');
                resp.success = true;
            } catch (Exception e) {
                resp.success = false;
                resp.errorMessage = e.getMessage();
                resp.recordsJson = '[]';
                resp.recordCount = 0;
            }
            responses.add(resp);
        }
        return responses;
    }

    private static Integer countList(Map<String, Object> m, String listKey) {
        if (m == null || !m.containsKey(listKey)) return 0;
        Object v = m.get(listKey);
        if (v instanceof List<Object>) return ((List<Object>) v).size();
        return 0;
    }
}
