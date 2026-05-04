/**
 * HTTP callout mock for Fleet Guardian tests.
 *
 * Salesforce blocks real HTTP callouts in test execution; you must
 * register a mock that intercepts callouts and returns canned data.
 *
 * This mock matches MCP JSON-RPC envelopes by tool name (parsed from
 * the request body) and returns realistic responses that exercise
 * each service method's code paths.
 */
@isTest
public class FleetGuardianMcpMockProvider implements HttpCalloutMock {

    // Toggle this from a test to make every callout fail (HTTP 500)
    public static Boolean simulateError = false;
    public static Integer simulateStatusCode = 200;

    public HttpResponse respond(HttpRequest req) {
        HttpResponse res = new HttpResponse();
        res.setHeader('Content-Type', 'application/json');

        if (simulateError) {
            res.setStatusCode(simulateStatusCode);
            res.setBody('{"error":"simulated upstream failure"}');
            return res;
        }

        // Parse the JSON-RPC envelope to determine which tool was called
        Map<String, Object> envelope;
        try {
            envelope = (Map<String, Object>) JSON.deserializeUntyped(req.getBody());
        } catch (Exception e) {
            res.setStatusCode(400);
            res.setBody('{"error":"unparseable request"}');
            return res;
        }

        Map<String, Object> params = (Map<String, Object>) envelope.get('params');
        String toolName = String.valueOf(params.get('name'));
        String requestId = String.valueOf(envelope.get('id'));

        Map<String, Object> result = buildToolResult(toolName, (Map<String, Object>) params.get('arguments'));

        Map<String, Object> rpcResponse = new Map<String, Object>{
            'jsonrpc' => '2.0',
            'id' => requestId,
            'result' => result
        };

        res.setStatusCode(200);
        res.setBody(JSON.serialize(rpcResponse));
        return res;
    }

    private Map<String, Object> buildToolResult(String toolName, Map<String, Object> args) {
        // ---------- AWS MCP tools ----------
        if (toolName == 'list_user_devices') {
            return new Map<String, Object>{
                'devices' => new List<Object>{
                    new Map<String, Object>{
                        'device_id' => 'DEV-001',
                        'model' => 'MacBook Pro 16',
                        'health_score' => 85
                    },
                    new Map<String, Object>{
                        'device_id' => 'DEV-002',
                        'model' => 'Dell Latitude 7430',
                        'health_score' => 42
                    }
                }
            };
        }
        if (toolName == 'get_device_health') {
            return new Map<String, Object>{
                'device_id' => args.get('device_id'),
                'health_score' => 42,
                'status' => 'degraded',
                'thermal_events' => 12,
                'battery_health' => 38
            };
        }
        if (toolName == 'find_repeat_offenders') {
            return new Map<String, Object>{
                'repeat_offenders' => new List<Object>{
                    new Map<String, Object>{
                        'user_email' => 'jordan.lee@acme.com',
                        'replacement_count' => 3
                    }
                }
            };
        }
        if (toolName == 'recommend_replacement_action') {
            return new Map<String, Object>{
                'risk_score' => 82,
                'action_band' => 'replace_with_approval',
                'reasoning' => 'Device has thermal runaway pattern matching BATCH-2024-Q3-DELL recall criteria; user has 3 prior replacements suggesting manager review needed.'
            };
        }
        if (toolName == 'office_health_report') {
            return new Map<String, Object>{
                'office' => args.get('office_name'),
                'total_devices' => 145,
                'healthy_count' => 98,
                'degraded_count' => 35,
                'critical_count' => 12
            };
        }
        if (toolName == 'list_batch_devices') {
            return new Map<String, Object>{
                'batch_id' => args.get('batch_id'),
                'devices' => new List<Object>{
                    new Map<String, Object>{ 'device_id' => 'DEV-100', 'health' => 'critical' },
                    new Map<String, Object>{ 'device_id' => 'DEV-101', 'health' => 'critical' },
                    new Map<String, Object>{ 'device_id' => 'DEV-102', 'health' => 'degraded' }
                },
                'failure_rate' => 0.78
            };
        }

        // ---------- ServiceNow MCP tools ----------
        if (toolName == 'create_incident') {
            return new Map<String, Object>{
                'sys_id' => 'a1b2c3d4e5f6g7h8',
                'number' => 'INC0010234',
                'short_description' => args.get('short_description'),
                'priority' => args.get('priority'),
                'state' => '1'
            };
        }
        if (toolName == 'list_table_records') {
            return new Map<String, Object>{
                'records' => new List<Object>{
                    new Map<String, Object>{ 'sys_id' => 's1', 'number' => 'INC0010230' },
                    new Map<String, Object>{ 'sys_id' => 's2', 'number' => 'INC0010231' }
                }
            };
        }
        if (toolName == 'update_record') {
            return new Map<String, Object>{
                'sys_id' => args.get('sys_id'),
                'updated' => true
            };
        }
        if (toolName == 'query_cmdb_ci') {
            return new Map<String, Object>{
                'cis' => new List<Object>{
                    new Map<String, Object>{ 'sys_id' => 'ci1', 'name' => 'DEV-001' }
                }
            };
        }

        // Unknown tool — return generic
        return new Map<String, Object>{ 'unknown_tool' => toolName };
    }
}
