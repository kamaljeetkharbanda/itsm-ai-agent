/**
 * Fleet Guardian — ServiceNow MCP action: query_cmdb_ci
 */
public with sharing class FGSnQueryCmdbCi {

    private static final String NAMED_CREDENTIAL = 'SERVICENOW_MCP';

    public class Request {
        @InvocableVariable(label='CI Query' description='ServiceNow encoded query for CMDB e.g. category=hardware^name=DEV-001' required=true)
        public String ciQuery;
    }

    public class Response {
        @InvocableVariable(label='CIs JSON')
        public String cisJson;
        @InvocableVariable(label='CI Count')
        public Integer ciCount;
        @InvocableVariable(label='Success')
        public Boolean success;
        @InvocableVariable(label='Error')
        public String errorMessage;
    }

    @InvocableMethod(
        label='Query ServiceNow CMDB CI'
        description='Query the ServiceNow CMDB for configuration items. Used for batch and asset configuration lookups.'
        category='Fleet Guardian'
    )
    public static List<Response> invoke(List<Request> requests) {
        List<Response> responses = new List<Response>();
        for (Request req : requests) {
            Response resp = new Response();
            try {
                Map<String, Object> result = McpJsonRpcClient.callTool(
                    NAMED_CREDENTIAL,
                    'list_ci',
                    new Map<String, Object>{ 'ci_query' => req.ciQuery }
                );

                resp.cisJson = McpJsonRpcClient.resultAsJson(result);
                resp.ciCount = countList(result, 'cis');
                resp.success = true;
            } catch (Exception e) {
                resp.success = false;
                resp.errorMessage = e.getMessage();
                resp.cisJson = '[]';
                resp.ciCount = 0;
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
