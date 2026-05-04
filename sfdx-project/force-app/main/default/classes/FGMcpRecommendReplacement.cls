/**
 * Fleet Guardian — AWS MCP action: recommend_replacement_action
 *
 * v4 changes:
 *   - Apex field renamed: serialNumber -> deviceId (matches agent schema)
 *   - re-added userEmail @InvocableVariable (accepted but not forwarded)
 *   - Lambda payload key stays 'serial_number'
 */
public with sharing class FGMcpRecommendReplacement {

    private static final String NAMED_CREDENTIAL = 'AWS_MCP';

    public class Request {
        @InvocableVariable(label='Device ID' description='Device serial number to evaluate, format SN-XXXXX' required=true)
        public String deviceId;
        @InvocableVariable(label='User Email' description='Optional user email for context (accepted for schema parity; not forwarded to MCP)' required=false)
        public String userEmail;
    }

    public class Response {
        @InvocableVariable(label='Recommendation JSON' description='Full recommendation with action, urgency, reasoning')
        public String recommendationJson;
        @InvocableVariable(label='Action' description='monitor | diagnostic | replace | block_stolen')
        public String action;
        @InvocableVariable(label='Approval Required' description='Whether the action requires manager approval')
        public Boolean approvalRequired;
        @InvocableVariable(label='Urgency')
        public String urgency;
        @InvocableVariable(label='Reasoning' description='Human-readable rationale')
        public String reasoning;
        @InvocableVariable(label='Success')
        public Boolean success;
        @InvocableVariable(label='Error')
        public String errorMessage;
    }

    @InvocableMethod(
        label='Recommend Replacement Action'
        description='Returns the recommended action band for a device based on Fleet Guardian risk-band policy.'
        category='Fleet Guardian'
    )
    public static List<Response> invoke(List<Request> requests) {
        List<Response> responses = new List<Response>();
        for (Request req : requests) {
            Response resp = new Response();
            try {
                Map<String, Object> result = McpJsonRpcClient.callTool(
                    NAMED_CREDENTIAL,
                    'recommend_replacement_action',
                    new Map<String, Object>{ 'serial_number' => req.deviceId }
                );
                resp.recommendationJson = McpJsonRpcClient.resultAsJson(result);
                resp.action = McpJsonRpcClient.getString(result, 'action');
                resp.urgency = McpJsonRpcClient.getString(result, 'urgency');
                resp.reasoning = McpJsonRpcClient.getString(result, 'reasoning');
                Object approvalRaw = result.get('approval_required');
                resp.approvalRequired = approvalRaw instanceof Boolean ? (Boolean) approvalRaw : false;
                resp.success = true;
            } catch (Exception e) {
                resp.success = false;
                resp.errorMessage = e.getMessage();
                resp.recommendationJson = '{}';
            }
            responses.add(resp);
        }
        return responses;
    }
}
