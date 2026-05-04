/**
 * Fleet Guardian — AWS MCP action: list_batch_devices
 */
public with sharing class FGMcpListBatchDevices {

    private static final String NAMED_CREDENTIAL = 'AWS_MCP';

    public class Request {
        @InvocableVariable(label='Batch ID' description='Manufacturing batch ID e.g. BATCH-2024-Q3-DELL' required=true)
        public String batchId;
    }

    public class Response {
        @InvocableVariable(label='Batch Devices JSON')
        public String batchJson;
        @InvocableVariable(label='Device Count')
        public Integer deviceCount;
        @InvocableVariable(label='Failure Rate' description='Fraction of devices in this batch with degraded/critical status')
        public Decimal failureRate;
        @InvocableVariable(label='Success')
        public Boolean success;
        @InvocableVariable(label='Error')
        public String errorMessage;
    }

    @InvocableMethod(
        label='List Batch Devices'
        description='Lists all devices in a manufacturing batch. Used for batch-wide recall analysis.'
        category='Fleet Guardian'
    )
    public static List<Response> invoke(List<Request> requests) {
        List<Response> responses = new List<Response>();
        for (Request req : requests) {
            Response resp = new Response();
            try {
                Map<String, Object> result = McpJsonRpcClient.callTool(
                    NAMED_CREDENTIAL,
                    'list_batch_devices',
                    new Map<String, Object>{ 'batch_id' => req.batchId }
                );
                resp.batchJson = McpJsonRpcClient.resultAsJson(result);
                resp.deviceCount = countList(result, 'devices');
                resp.failureRate = extractDec(result, 'failure_rate');
                resp.success = true;
            } catch (Exception e) {
                resp.success = false;
                resp.errorMessage = e.getMessage();
                resp.batchJson = '[]';
                resp.deviceCount = 0;
                resp.failureRate = 0.0;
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

    private static Decimal extractDec(Map<String, Object> m, String key) {
        if (m == null || !m.containsKey(key)) return null;
        Object v = m.get(key);
        if (v == null) return null;
        if (v instanceof Decimal) return (Decimal) v;
        if (v instanceof Integer) return Decimal.valueOf((Integer) v);
        try { return Decimal.valueOf(String.valueOf(v)); } catch (Exception e) { return null; }
    }
}
