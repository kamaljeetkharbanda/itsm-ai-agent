/**
 * Fleet Guardian — AWS MCP action: office_health_report
 *
 * v3 changes: parameter renamed from office_name to office (per MCP tool schema)
 * Valid values: NYC, SF, Austin, London, Singapore, Tokyo, Remote-US, Remote-EMEA
 */
public with sharing class FGMcpOfficeHealthReport {

    private static final String NAMED_CREDENTIAL = 'AWS_MCP';

    public class Request {
        @InvocableVariable(label='Office' description='Office name. Valid: NYC, SF, Austin, London, Singapore, Tokyo, Remote-US, Remote-EMEA' required=true)
        public String office;
    }

    public class Response {
        @InvocableVariable(label='Report JSON' description='Full office health aggregation')
        public String reportJson;
        @InvocableVariable(label='Total Devices')
        public Integer totalDevices;
        @InvocableVariable(label='Critical Count' description='Devices with risk_score >= 90')
        public Integer criticalCount;
        @InvocableVariable(label='Degraded Count' description='Devices with risk_score >= 75')
        public Integer degradedCount;
        @InvocableVariable(label='Stolen Count')
        public Integer stolenCount;
        @InvocableVariable(label='Success')
        public Boolean success;
        @InvocableVariable(label='Error')
        public String errorMessage;
    }

    @InvocableMethod(
        label='Office Health Report'
        description='Aggregates device health metrics for a specific office. Returns total devices, average risk_score, degraded/critical/stolen counts.'
        category='Fleet Guardian'
    )
    public static List<Response> invoke(List<Request> requests) {
        List<Response> responses = new List<Response>();
        for (Request req : requests) {
            Response resp = new Response();
            try {
                Map<String, Object> result = McpJsonRpcClient.callTool(
                    NAMED_CREDENTIAL,
                    'office_health_report',
                    new Map<String, Object>{ 'office' => req.office }
                );
                resp.reportJson = McpJsonRpcClient.resultAsJson(result);
                resp.totalDevices = extractInt(result, 'total_devices');
                resp.criticalCount = extractInt(result, 'critical_count');
                resp.degradedCount = extractInt(result, 'degraded_count');
                resp.stolenCount = extractInt(result, 'stolen_count');
                resp.success = true;
            } catch (Exception e) {
                resp.success = false;
                resp.errorMessage = e.getMessage();
                resp.reportJson = '{}';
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