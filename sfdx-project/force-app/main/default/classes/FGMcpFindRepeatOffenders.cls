/**
 * Fleet Guardian — AWS MCP action: find_repeat_offenders
 *
 * v4 changes: re-added windowDays @InvocableVariable to match the agent
 * schema declared in the Agent Script. windowDays is accepted but not
 * forwarded to the Lambda (Lambda spec uses min_replacements only).
 */
public with sharing class FGMcpFindRepeatOffenders {

    private static final String NAMED_CREDENTIAL = 'AWS_MCP';

    public class Request {
        @InvocableVariable(label='Min Replacements' description='Minimum historical replacements to flag a user. Default 3. Range 2-10.' required=false)
        public Integer minReplacements;
        @InvocableVariable(label='Window Days' description='Look-back window in days (accepted for schema compatibility; not currently forwarded to MCP)' required=false)
        public Integer windowDays;
    }

    public class Response {
        @InvocableVariable(label='Repeat Offenders JSON')
        public String offendersJson;
        @InvocableVariable(label='Offender Count')
        public Integer offenderCount;
        @InvocableVariable(label='Success')
        public Boolean success;
        @InvocableVariable(label='Error')
        public String errorMessage;
    }

    @InvocableMethod(
        label='Find Repeat Offenders'
        description='Returns users with multiple historical device replacements. Used to detect patterns suggesting user-driven damage vs hardware fault.'
        category='Fleet Guardian'
    )
    public static List<Response> invoke(List<Request> requests) {
        List<Response> responses = new List<Response>();
        for (Request req : requests) {
            Response resp = new Response();
            try {
                Map<String, Object> args = new Map<String, Object>();
                if (req.minReplacements != null) args.put('min_replacements', req.minReplacements);
                // windowDays accepted for agent-schema parity; not forwarded

                Map<String, Object> result = McpJsonRpcClient.callTool(
                    NAMED_CREDENTIAL,
                    'find_repeat_offenders',
                    args
                );
                resp.offendersJson = McpJsonRpcClient.resultAsJson(result);
                resp.offenderCount = countList(result, 'repeat_offenders');
                resp.success = true;
            } catch (Exception e) {
                resp.success = false;
                resp.errorMessage = e.getMessage();
                resp.offendersJson = '[]';
                resp.offenderCount = 0;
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
