/**
 * Combined test class for all 10 Fleet Guardian agent action classes.
 *
 * v4 changes: updated test field references to match v4 action classes:
 *   - FGMcpListUserDevices: req.email -> req.userEmail
 *   - FGMcpGetDeviceHealth: req.serialNumber -> req.deviceId
 *   - FGMcpRecommendReplacement: req.serialNumber -> req.deviceId
 */
@isTest
private class FleetGuardianActionsTest {

    // ------------------ AWS MCP actions ------------------

    @isTest
    static void test_listUserDevices() {
        Test.setMock(HttpCalloutMock.class, new FleetGuardianMcpMockProvider());

        FGMcpListUserDevices.Request req = new FGMcpListUserDevices.Request();
        req.userEmail = 'kamaljeet@acme.com';

        Test.startTest();
        List<FGMcpListUserDevices.Response> r = FGMcpListUserDevices.invoke(
            new List<FGMcpListUserDevices.Request>{ req }
        );
        Test.stopTest();

        System.assertEquals(true, r[0].success);
    }

    @isTest
    static void test_listUserDevices_errorPath() {
        FleetGuardianMcpMockProvider.simulateError = true;
        FleetGuardianMcpMockProvider.simulateStatusCode = 500;
        Test.setMock(HttpCalloutMock.class, new FleetGuardianMcpMockProvider());

        FGMcpListUserDevices.Request req = new FGMcpListUserDevices.Request();
        req.userEmail = 'unknown@acme.com';

        Test.startTest();
        List<FGMcpListUserDevices.Response> r = FGMcpListUserDevices.invoke(
            new List<FGMcpListUserDevices.Request>{ req }
        );
        Test.stopTest();

        System.assertEquals(false, r[0].success);
        System.assertNotEquals(null, r[0].errorMessage);

        FleetGuardianMcpMockProvider.simulateError = false;
        FleetGuardianMcpMockProvider.simulateStatusCode = 200;
    }

    @isTest
    static void test_getDeviceHealth() {
        Test.setMock(HttpCalloutMock.class, new FleetGuardianMcpMockProvider());

        FGMcpGetDeviceHealth.Request req = new FGMcpGetDeviceHealth.Request();
        req.deviceId = 'SN-00001';

        Test.startTest();
        List<FGMcpGetDeviceHealth.Response> r = FGMcpGetDeviceHealth.invoke(
            new List<FGMcpGetDeviceHealth.Request>{ req }
        );
        Test.stopTest();

        System.assertEquals(true, r[0].success);
    }

    @isTest
    static void test_findRepeatOffenders_withParams() {
        Test.setMock(HttpCalloutMock.class, new FleetGuardianMcpMockProvider());

        FGMcpFindRepeatOffenders.Request req = new FGMcpFindRepeatOffenders.Request();
        req.minReplacements = 3;
        req.windowDays = 90;

        Test.startTest();
        List<FGMcpFindRepeatOffenders.Response> r = FGMcpFindRepeatOffenders.invoke(
            new List<FGMcpFindRepeatOffenders.Request>{ req }
        );
        Test.stopTest();

        System.assertEquals(true, r[0].success);
    }

    @isTest
    static void test_findRepeatOffenders_noParams() {
        Test.setMock(HttpCalloutMock.class, new FleetGuardianMcpMockProvider());

        FGMcpFindRepeatOffenders.Request req = new FGMcpFindRepeatOffenders.Request();

        Test.startTest();
        List<FGMcpFindRepeatOffenders.Response> r = FGMcpFindRepeatOffenders.invoke(
            new List<FGMcpFindRepeatOffenders.Request>{ req }
        );
        Test.stopTest();

        System.assertEquals(true, r[0].success);
    }

    @isTest
    static void test_recommendReplacement() {
        Test.setMock(HttpCalloutMock.class, new FleetGuardianMcpMockProvider());

        FGMcpRecommendReplacement.Request req = new FGMcpRecommendReplacement.Request();
        req.deviceId = 'SN-00002';

        Test.startTest();
        List<FGMcpRecommendReplacement.Response> r = FGMcpRecommendReplacement.invoke(
            new List<FGMcpRecommendReplacement.Request>{ req }
        );
        Test.stopTest();

        System.assertEquals(true, r[0].success);
    }

    @isTest
    static void test_officeHealthReport() {
        Test.setMock(HttpCalloutMock.class, new FleetGuardianMcpMockProvider());

        FGMcpOfficeHealthReport.Request req = new FGMcpOfficeHealthReport.Request();
        req.office = 'London';

        Test.startTest();
        List<FGMcpOfficeHealthReport.Response> r = FGMcpOfficeHealthReport.invoke(
            new List<FGMcpOfficeHealthReport.Request>{ req }
        );
        Test.stopTest();

        System.assertEquals(true, r[0].success);
    }

    @isTest
    static void test_listBatchDevices() {
        Test.setMock(HttpCalloutMock.class, new FleetGuardianMcpMockProvider());

        FGMcpListBatchDevices.Request req = new FGMcpListBatchDevices.Request();
        req.batchId = 'BATCH-2024-Q3-DELL';

        Test.startTest();
        List<FGMcpListBatchDevices.Response> r = FGMcpListBatchDevices.invoke(
            new List<FGMcpListBatchDevices.Request>{ req }
        );
        Test.stopTest();

        System.assertEquals(true, r[0].success);
    }

    // ------------------ ServiceNow MCP actions ------------------

    @isTest
    static void test_createIncident_full() {
        Test.setMock(HttpCalloutMock.class, new FleetGuardianMcpMockProvider());

        FGSnCreateIncident.Request req = new FGSnCreateIncident.Request();
        req.shortDescription = 'Laptop overheating';
        req.description = 'User reports thermal events; SN-00002 risk 82.';
        req.priority = '2';
        req.assignmentGroup = 'IT-Hardware-Replacement';
        req.callerEmail = 'jordan.lee@acme.com';
        req.cmdbCi = 'SN-00002';

        Test.startTest();
        List<FGSnCreateIncident.Response> r = FGSnCreateIncident.invoke(
            new List<FGSnCreateIncident.Request>{ req }
        );
        Test.stopTest();

        System.assertEquals(true, r[0].success);
    }

    @isTest
    static void test_createIncident_minimal() {
        Test.setMock(HttpCalloutMock.class, new FleetGuardianMcpMockProvider());

        FGSnCreateIncident.Request req = new FGSnCreateIncident.Request();
        req.shortDescription = 'Quick test';
        req.description = 'Just the basics';

        Test.startTest();
        List<FGSnCreateIncident.Response> r = FGSnCreateIncident.invoke(
            new List<FGSnCreateIncident.Request>{ req }
        );
        Test.stopTest();

        System.assertEquals(true, r[0].success);
    }

    @isTest
    static void test_createIncident_errorPath() {
        FleetGuardianMcpMockProvider.simulateError = true;
        FleetGuardianMcpMockProvider.simulateStatusCode = 503;
        Test.setMock(HttpCalloutMock.class, new FleetGuardianMcpMockProvider());

        FGSnCreateIncident.Request req = new FGSnCreateIncident.Request();
        req.shortDescription = 'Test';
        req.description = 'Test';

        Test.startTest();
        List<FGSnCreateIncident.Response> r = FGSnCreateIncident.invoke(
            new List<FGSnCreateIncident.Request>{ req }
        );
        Test.stopTest();

        System.assertEquals(false, r[0].success);

        FleetGuardianMcpMockProvider.simulateError = false;
        FleetGuardianMcpMockProvider.simulateStatusCode = 200;
    }

    @isTest
    static void test_listTableRecords() {
        Test.setMock(HttpCalloutMock.class, new FleetGuardianMcpMockProvider());

        FGSnListTableRecords.Request req = new FGSnListTableRecords.Request();
        req.tableName = 'incident';
        req.query = 'active=true^priority=1';
        req.queryLimit = 10;

        Test.startTest();
        List<FGSnListTableRecords.Response> r = FGSnListTableRecords.invoke(
            new List<FGSnListTableRecords.Request>{ req }
        );
        Test.stopTest();

        System.assertEquals(true, r[0].success);
    }

    @isTest
    static void test_listTableRecords_defaults() {
        Test.setMock(HttpCalloutMock.class, new FleetGuardianMcpMockProvider());

        FGSnListTableRecords.Request req = new FGSnListTableRecords.Request();
        req.tableName = 'problem';

        Test.startTest();
        FGSnListTableRecords.invoke(new List<FGSnListTableRecords.Request>{ req });
        Test.stopTest();
    }

    @isTest
    static void test_updateRecord_validJson() {
        Test.setMock(HttpCalloutMock.class, new FleetGuardianMcpMockProvider());

        FGSnUpdateRecord.Request req = new FGSnUpdateRecord.Request();
        req.tableName = 'incident';
        req.sysId = 'a1b2c3d4';
        req.fieldsJson = '{"state":"6","close_notes":"Resolved by Fleet Guardian"}';

        Test.startTest();
        List<FGSnUpdateRecord.Response> r = FGSnUpdateRecord.invoke(
            new List<FGSnUpdateRecord.Request>{ req }
        );
        Test.stopTest();

        System.assertEquals(true, r[0].success);
    }

    @isTest
    static void test_updateRecord_invalidJson() {
        Test.setMock(HttpCalloutMock.class, new FleetGuardianMcpMockProvider());

        FGSnUpdateRecord.Request req = new FGSnUpdateRecord.Request();
        req.tableName = 'incident';
        req.sysId = 'a1b2c3d4';
        req.fieldsJson = 'not-json-at-all';

        Test.startTest();
        List<FGSnUpdateRecord.Response> r = FGSnUpdateRecord.invoke(
            new List<FGSnUpdateRecord.Request>{ req }
        );
        Test.stopTest();

        System.assertEquals(false, r[0].success);
    }

    @isTest
    static void test_queryCmdbCi() {
        Test.setMock(HttpCalloutMock.class, new FleetGuardianMcpMockProvider());

        FGSnQueryCmdbCi.Request req = new FGSnQueryCmdbCi.Request();
        req.ciQuery = 'category=hardware';

        Test.startTest();
        List<FGSnQueryCmdbCi.Response> r = FGSnQueryCmdbCi.invoke(
            new List<FGSnQueryCmdbCi.Request>{ req }
        );
        Test.stopTest();

        System.assertEquals(true, r[0].success);
    }
}
