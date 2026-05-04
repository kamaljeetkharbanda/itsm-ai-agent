/**
 * Fleet Guardian — AWS MCP action: get_device_health
 *
 * v4 changes: Apex field renamed from serialNumber → deviceId to match the
 * agent schema declared in the Agent Script. The Lambda payload key stays
 * 'serial_number' because that's the MCP tool spec.
 */
public with sharing class FGMcpGetDeviceHealth {

    private static final String NAMED_CREDENTIAL = 'AWS_MCP';

    public class Request {
        @InvocableVariable(label='Device ID' description='Device serial number, format SN-XXXXX (e.g. SN-00234)' required=true)
        public String deviceId;
    }

    public class Response {
        @InvocableVariable(label='Health JSON' description='Full JSON of device health record')
        public String healthJson;
        @InvocableVariable(label='Risk Score' description='Numeric risk score 0-100')
        public Integer riskScore;
        @InvocableVariable(label='Status' description='Device status field')
        public String status;
        @InvocableVariable(label='Success')
        public Boolean success;
        @InvocableVariable(label='Error')
        public String errorMessage;
    }

    @InvocableMethod(
        label='Get Device Health'
        description='Returns current health metrics for a single device by serial number. Includes risk_score, status, and warranty info.'
        category='Fleet Guardian'
    )
    public static List<Response> invoke(List<Request> requests) {
        List<Response> responses = new List<Response>();
        for (Request req : requests) {
            Response resp = new Response();
            try {
                Map<String, Object> result = McpJsonRpcClient.callTool(
                    NAMED_CREDENTIAL,
                    'get_device_health',
                    new Map<String, Object>{ 'serial_number' => req.deviceId }
                );
                resp.healthJson = McpJsonRpcClient.resultAsJson(result);
                resp.riskScore = extractInt(result, 'risk_score');
                resp.status = McpJsonRpcClient.getString(result, 'status');
                resp.success = true;
            } catch (Exception e) {
                resp.success = false;
                resp.errorMessage = e.getMessage();
                resp.healthJson = '{}';
            }
            responses.add(resp);
        }
        return responses;
    }

    private static Integer extractInt(Map<String, Object> m, String key) {
        if (m == null || !m.containsKey(key)) return null;
        Object v = m.get(key);
        if (v == null) return null;
        if (v instanceof Integer) return (Integer) v;
        if (v instanceof Decimal) return ((Decimal) v).intValue();
        try { return Integer.valueOf(String.valueOf(v)); } catch (Exception e) { return null; }
    }
}
