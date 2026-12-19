SRI ANANDHA JEWELERS - FLASK + DYNAMODB STARTER PROJECT

1. REQUIREMENTS
- Python 3.10+
- AWS account
- DynamoDB tables created in the same AWS region as the app
- For local testing, configure AWS credentials using `aws configure`.
  On EC2, attach an IAM instance role instead. Do not put access keys in app.py.

2. CREATE DYNAMODB TABLES (Partition key / Sort key)
- SJ_Users: email (String) / no sort key
- SJ_Wishlist: email (String) + product_id (String)
- SJ_Cart: email (String) + product_id (String)
- SJ_Orders: email (String) + order_id (String)

Use the exact table names above, or set the environment variables in app.py.

3. INSTALL AND RUN LOCALLY
python -m venv venv
# Windows: venv\Scripts\activate
# Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
Set AWS_REGION if needed (default ap-south-1).
Set FLASK_SECRET_KEY to a long random value.
python app.py
Open http://127.0.0.1:5000

4. EC2 DEPLOYMENT OUTLINE
- Launch an Ubuntu EC2 instance.
- Create and attach an IAM role with only the DynamoDB permissions listed below.
- Install Python, pip and the project requirements.
- Copy the project to EC2.
- Set FLASK_SECRET_KEY and AWS_REGION as environment variables.
- Run behind Gunicorn and a reverse proxy such as Nginx.
- Use HTTPS before public use. Do not expose Flask's development server directly.

5. IAM POLICY EXAMPLE
Replace REGION and ACCOUNT_ID with your values. This policy assumes these four table names.
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": [
      "dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem",
      "dynamodb:DeleteItem", "dynamodb:Query"
    ],
    "Resource": [
      "arn:aws:dynamodb:REGION:ACCOUNT_ID:table/SJ_Users",
      "arn:aws:dynamodb:REGION:ACCOUNT_ID:table/SJ_Wishlist",
      "arn:aws:dynamodb:REGION:ACCOUNT_ID:table/SJ_Cart",
      "arn:aws:dynamodb:REGION:ACCOUNT_ID:table/SJ_Orders"
    ]
  }]
}

6. SECURITY NOTES
- Passwords are hashed; raw passwords are never stored.
- Use an EC2 IAM role, not long-lived access keys on the server.
- Change FLASK_SECRET_KEY to a strong secret and keep it private.
- Add HTTPS, CSRF protection, rate limiting, secure cookie settings and input validation before production.
- Checkout is a demo only; no card/payment information is collected.
- Product images are sample remote image URLs. Replace with licensed images from the shop.
- This starter uses a small in-code product list. A production version can move products into a DynamoDB table or admin catalogue.
