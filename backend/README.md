# DermaSphere API

FastAPI service for the DermaSphere MySQL-backed skincare marketplace.

## Local setup

1. Fill in `backend\.env` (or copy `backend\.env.example` there). Replace `REPLACE_WITH_APP_PASSWORD` in `MYSQL_URL` with the same application-user password used in `sql/001_setup.sql`, and set a random `JWT_SECRET` of at least 32 characters. URL-encode special characters in the database password. Start the API from the `backend` directory so Pydantic loads this file.
2. Install MySQL Server 8.4. On Windows, run MySQL Configurator as Administrator to initialize the server and install/start its Windows service. For local development, use port `3306`, TCP/IP on localhost, and do not open the firewall.
3. In MySQL Workbench, connect as the MySQL administrator. Open `backend\sql\001_setup.sql`, replace `REPLACE_WITH_A_STRONG_PASSWORD` with a new strong app password, and run the script once.
4. Ensure the application password in `MYSQL_URL` matches the one from the SQL setup. Keep `.env` local and never commit it.
5. Install dependencies: `python -m venv .venv`, activate it, then `pip install -r requirements.txt`.
6. Start the API from this directory with `uvicorn app.main:app --reload`.
7. Check `http://localhost:8000/api/health` and open `/docs` for the interactive API reference.

The API creates the initial relational schema at startup for local development. After setting `MYSQL_URL`, start the API and check `http://localhost:8000/api/health`; SQLAlchemy creates the application tables. Production schema changes should be managed with reviewed migrations.

## SSLCOMMERZ BDT checkout

1. Register for an SSLCOMMERZ sandbox merchant account and use its sandbox Store ID and Store Password. Put them in the backend `.env` as `SSLCOMMERZ_STORE_ID` and `SSLCOMMERZ_STORE_PASSWORD`; keep these credentials server-side and never add them to frontend variables.
2. Keep `SSLCOMMERZ_IS_SANDBOX=true` for tests. Configure `FRONTEND_URL=http://localhost:3000` and `BACKEND_URL` for the API. The provider must be able to reach the callback URLs, so local testing requires a public HTTPS tunnel to port 8000; use that HTTPS URL for `BACKEND_URL`. Do not expose the database port.
3. Ensure the frontend URL is included in `FRONTEND_ORIGINS`, then restart the backend from this directory. Startup creates the new `order_payments` table without altering existing order or product records.
4. Sign in as a customer, add an approved in-stock product to the cart, and complete the checkout form. SSLCOMMERZ receives the BDT total calculated from database prices. After returning, the order page displays the payment status retrieved from the API.
5. Use the SSLCOMMERZ sandbox payment details from its [official integration documentation](https://developer.sslcommerz.com/doc/v4/). Configure the callback/IPN URL in the merchant panel if required by the sandbox account.

The backend validates transactions server-to-server with the SSLCOMMERZ transaction query and order-validation APIs, comparing the transaction ID, amount, and BDT currency with the stored order. Browser return parameters alone never mark an order paid. Card details are not stored. Failed, cancelled, and expired transactions release reserved stock and restore the cart; paid orders cannot be cancelled without a refund flow. Local automated payment tests mock provider responses and do not replace an end-to-end sandbox payment.

## Security notes

Registration supports customer and seller accounts; it never accepts administrator role assignment. Store production secrets outside source control. All private routes verify the signed bearer token and resource ownership/role.
