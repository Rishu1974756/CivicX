# eGov DIGIT PGR v2 Official Technical Reference

- **Platform**: eGov Foundation DIGIT Public Grievance Redressal (PGR v2)
- **Official Documentation**: https://docs.digit.org/platform/functional-modules/public-grievance-redressal-pgr
- **Integration Method**: Authorized Municipal / State Deployment REST API (disabled by default until `DIGIT_PGR_ENABLED=true`, `DIGIT_PGR_BASE_URL`, `DIGIT_PGR_TENANT_ID`, and `DIGIT_PGR_AUTH_TOKEN` are authorized).
- **Documented Endpoints**:
  - `POST /pgr-services/v2/request/_create`: Creates a citizen service request with `RequestInfo`, `service` (`tenantId`, `serviceCode`, `description`, `address.locality.code`, `address.geoLocation`, `citizen.mobileNumber`), and `workflow` (`action: "APPLY"`).
  - `POST /pgr-services/v2/request/_search`: Queries request lifecycle states (`PENDINGFORASSIGNMENT`, `PENDINGATLME`, `PENDINGATSUPERVISOR`, `RESOLVED`, `CLOSEDAFTERRESOLUTION`, `REJECTED`).
- **State Implementations**: Adopted by Punjab mSeva (Department of Local Government, Punjab) and multiple state urban digital missions.
- **Citizen Submission Guidance**:
  1. Ensure a valid 10-digit Indian citizen mobile number and precise GPS coordinates are attached.
  2. Include locality/ward context and nearest landmark so Last Mile Employee (LME) assignment routes accurately.
  3. Preserve the returned `serviceRequestId` for live status searches.
