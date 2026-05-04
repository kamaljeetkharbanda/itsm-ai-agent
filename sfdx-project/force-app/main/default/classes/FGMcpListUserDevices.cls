/**
 * Fleet Guardian — AWS MCP action: list_user_devices
 *
 * v4 changes: Apex field renamed from email → userEmail to match the agent
 * schema declared in the Agent Script. The Lambda payload key stays 'email'
 * because that's the MCP tool spec.
 */
public with sharing class FGMcpListUserDevices {

    private static final String NAMED_CREDENTIAL = 'AWS_MCP';

    public class Request {
        @InvocableVariable(label='User Email' description='Corporate email address of the employee whose devices to list' required=true)
        public String userEmail;
    }

    public class Response {
        @InvocableVariable(label='Devices JSON' description='JSON list of devices owned by the user')
        public String devicesJson;
        @InvocableVariable(label='Device Count' description='Number of devices owned by the user')
        public Integer deviceCount;
        @InvocableVariable(label='Success')
        public Boolean success;
        @InvocableVariable(label='Error')
        public String errorMessage;
    }

    @InvocableMethod(
        label='List User Devices'
        description='Returns all devices owned by an employee. Used at the start of any device-diagnostic workflow.'
        category='Fleet Guardian'
    )
    public static List<Response> invoke(List<Request> requests) {
        List<Response> responses = new List<Response>();
        for (Request req : requests) {
            Response resp = new Response();
            try {
                Map<String, Object> result = McpJsonRpcClient.callTool(
                    NAMED_CREDENTIAL,
                    'list_user_devices',
                    new Map<String, Object>{ 'email' => req.userEmail }
                );
                resp.devicesJson = McpJsonRpcClient.resultAsJson(result);
                resp.deviceCount = countList(result, 'devices');
                resp.success = true;
            } catch (Exception e) {
                resp.success = false;
                resp.errorMessage = e.getMessage();
                resp.devicesJson = '[]';
                resp.deviceCount = 0;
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
