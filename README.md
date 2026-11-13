# Lab 8: GraphQL Alongside REST

## 📊 REST vs. GraphQL Comparison (My Courses Screen)

| Metric | REST (Multi-request) | GraphQL (Single-request) |
| :--- | :--- | :--- |
| **Number of HTTP Requests** | 5 requests | 1 request |
| **Network Roundtrips** | 2 rounds (Sequential) | 1 round (Single pass) |
| **Payload Size** | ~1145 bytes | ~339 bytes |
| **Database SQL Queries** | 6 queries | 3 queries (via DataLoader) |

---

## 🧪 Experiment Results

1. **Experiment 1 (Field Typo):** Sending a GraphQL query with a non-existent field (`titel`) returns an HTTP status of `200 OK` with the error description contained in the `errors` payload, whereas REST returns a standard `400/422` error code.
2. **Experiment 2 (Null Propagation):** Removing `| None` from a required relationship field in the schema causes the entire parent object in `data` to nullify if a requested record is missing, due to GraphQL's strict null-propagation rule.
3. **Experiment 3 (Mutations via GET):** Attempting to execute a `likeCourse` mutation using an HTTP GET method is blocked by the router with a standard `400 Bad Request` status.
4. **Experiment 4 (N+1 Problem & Resolution):** Without `DataLoader`, nested relationship resolvers trigger a cascading number of SQL queries ($N+1$). Implementing batch loaders reduces database queries to a fixed $3$ queries regardless of related data volume.
5. **Experiment 5 (Server Protection):** 
   - `QueryDepthLimiter(max_depth=5)` successfully blocks deep recursive cycles.
   - `MaxAliasesLimiter(max_alias_count=10)` prevents alias overloading attacks.
   - `MaskErrors` hides internal database exceptions (such as SQLAlchemy/PostgreSQL stack traces), replacing them with a safe `"Unexpected error."` message.

---

## 🚀 Bonus Tasks Implementation

1. **Introspection Control (`DisableIntrospection`):** Integrated conditional environment-based introspection disabling via `.env` (`GRAPHQL_INTROSPECTION`), allowing production environments to secure schema details from unauthorized clients.
2. **Advanced Argument Validation (`check_limit` & `parse_id`):** Implemented strict input sanitization handlers that raise custom `GraphQLError` messages for invalid ID formats, negative pagination ranges, or out-of-range limits before queries ever reach the database layer.
3. **Automated Security Test Suite (`try_protection.py` & `flood_likes.py`):** Developed comprehensive test scripts verifying that depth limits, alias restrictions, and error masking behave correctly under attack simulations.