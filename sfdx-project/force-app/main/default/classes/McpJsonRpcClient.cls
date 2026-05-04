/**
 * Fleet Guardian — Shared HTTP/JSON-RPC client for MCP servers.
 *
 * v2 changes:
 *   - Use /mcp/ trailing-slash endpoint (FastMCP/Lambda Web Adapter requirement)
 *   - Accept application/json + text/event-stream (Streamable HTTP transport)
 *   - Parse SSE-formatted response bodies (extract JSON from "data:" lines)
 */
public with sharing class McpJsonRpcClient {

    public class McpException extends Exception {}

    /**
     * Calls a single MCP tool over JSON-RPC 2.0 via the given Named Credential.
     *
     * @param namedCredential Name of the configured Named Credential
     *                        (e.g. 'AWS_MCP', 'SERVICENOW_MCP').
     * @param toolName        MCP tool name (e.g. 'list_user_devices').
     * @param arguments       Map of tool arguments to send.
     * @return                The 'result' field from the JSON-RPC response,
     *                        as a Map<String, Object>.
     * @throws McpException   On callout failure, non-2xx HTTP status,
     *                        malformed JSON, or JSON-RPC error response.
     */
    public static Map<String, Object> callTool(
        String namedCredential,
        String toolName,
        Map<String, Object> arguments
    ) {
        if (String.isBlank(namedCredential)) {
            throw new McpException('namedCredential is required');
        }
        if (String.isBlank(toolName)) {
            throw new McpException('toolName is required');
        }
        if (arguments == null) {
            arguments = new Map<String, Object>();
        }

        // 1. Construct JSON-RPC envelope
        Map<String, Object> envelope = new Map<String, Object>{
            'jsonrpc' => '2.0',
            'id' => generateRequestId(),
            'method' => 'tools/call',
            'params' => new Map<String, Object>{
                'name' => toolName,
                'arguments' => arguments
            }
        };
        String requestBody = JSON.serialize(envelope);

        // 2. Build HTTP request
        HttpRequest req = new HttpRequest();
        // Trailing slash required — FastMCP returns 307 redirect without it
        req.setEndpoint('callout:' + namedCredential + '/mcp/');
        req.setMethod('POST');
        req.setHeader('Content-Type', 'application/json');
        // MCP Streamable HTTP transport returns SSE-formatted responses
        req.setHeader('Accept', 'application/json, text/event-stream');
        req.setTimeout(30000); // 30s — MCP tool calls can be slow (cold starts, DynamoDB scans)
        req.setBody(requestBody);

        // 3. Execute
        Http http = new Http();
        HttpResponse res;
        try {
            res = http.send(req);
        } catch (CalloutException e) {
            throw new McpException('Callout failed for ' + toolName + ': ' + e.getMessage());
        }

        // 4. Check HTTP status
        if (res.getStatusCode() < 200 || res.getStatusCode() >= 300) {
            throw new McpException(
                'HTTP ' + res.getStatusCode() + ' from ' + namedCredential
                + ' calling ' + toolName + ': ' + res.getBody()
            );
        }

        // 5. Extract JSON from response body — handle SSE format
        String rawBody = res.getBody();
        String jsonBody = extractJsonFromBody(rawBody);

        // 6. Parse JSON
        Map<String, Object> parsed;
        try {
            parsed = (Map<String, Object>) JSON.deserializeUntyped(jsonBody);
        } catch (Exception e) {
            throw new McpException(
                'Malformed JSON from ' + toolName + ': ' + jsonBody.left(500)
            );
        }

        // 7. Check JSON-RPC error
        if (parsed.containsKey('error')) {
            Object errObj = parsed.get('error');
            throw new McpException(
                'JSON-RPC error for ' + toolName + ': ' + JSON.serialize(errObj)
            );
        }

        // 8. Return the 'result' field
        if (!parsed.containsKey('result')) {
            throw new McpException(
                'Response missing result field for ' + toolName + ': ' + jsonBody.left(500)
            );
        }

        Object resultRaw = parsed.get('result');
        if (resultRaw instanceof Map<String, Object>) {
            return (Map<String, Object>) resultRaw;
        }
        // FastMCP servers sometimes wrap content in a list
        return new Map<String, Object>{ 'data' => resultRaw };
    }

    /**
     * Extract the JSON payload from an MCP Streamable HTTP response body.
     *
     * The body may be:
     *   (a) Plain JSON: {"jsonrpc":"2.0",...}
     *   (b) SSE format: lines starting with "event: " and "data: "
     *       e.g. "event: message\ndata: {\"jsonrpc\":\"2.0\",...}\n\n"
     *
     * Returns the JSON portion either way.
     */
    @TestVisible
    private static String extractJsonFromBody(String body) {
        if (String.isBlank(body)) return body;
        String trimmed = body.trim();
        // If body starts with '{', it's already JSON - return as-is
        if (trimmed.startsWith('{')) {
            return trimmed;
        }
        // Otherwise look for SSE 'data:' line(s) and extract their content
        // SSE format: "event: message\ndata: <JSON>\n\n"
        // Multiple data: lines may need concatenation per SSE spec, but MCP typically uses one
        List<String> lines = body.split('\n');
        List<String> dataLines = new List<String>();
        for (String line : lines) {
            if (line.startsWith('data:')) {
                // Strip 'data:' prefix and any leading space
                dataLines.add(line.substring(5).trim());
            }
        }
        if (dataLines.isEmpty()) {
            // Fallback: return original — JSON parser will report a clear error
            return body;
        }
        return String.join(dataLines, '');
    }

    /**
     * Convenience: extract a string field from the result map.
     * Returns empty string if missing or null.
     */
    public static String getString(Map<String, Object> result, String key) {
        if (result == null || !result.containsKey(key)) return '';
        Object v = result.get(key);
        return v == null ? '' : String.valueOf(v);
    }

    /**
     * Convenience: serialize the entire result back to JSON for the agent
     * to consume. Agents handle JSON strings well; this avoids forcing
     * us to define a typed Apex class for every tool's response shape.
     */
    public static String resultAsJson(Map<String, Object> result) {
        return result == null ? '{}' : JSON.serialize(result);
    }

    private static String generateRequestId() {
        // UUID-style identifier — datetime + random component
        return 'fg-' + System.now().getTime() + '-' + Math.round(Math.random() * 1000000);
    }
}
