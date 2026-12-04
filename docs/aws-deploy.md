# Moving the API to AWS (Lightsail)

**Why:** the free Render server sleeps after ~15 idle minutes and takes ~20–30 s to wake.
A Lightsail container service is one always-on server with its own HTTPS address, paid from AWS credits.

**What moves:** only the API (`apps/api`). Supabase (database + sign-in) and Vercel (website) stay.
**Safety net:** Render keeps running the whole time. The website only switches to AWS in step 7,
and switching back is one setting.

About 30–40 minutes of clicking, all in your browser. Nothing to install.

---

## 1. Turn on a spending alert (2 min)
So you never get a surprise bill.

1. Sign in at https://console.aws.amazon.com.
2. Search **Budgets** in the top search bar → **Create budget** → **Use a template** →
   **Monthly cost budget** → amount **15** USD → your email → **Create budget**.

## 2. Create the Lightsail container service (5 min + ~5 min waiting)
1. Open https://lightsail.aws.amazon.com → **Containers** tab → **Create container service**.
2. **Location:** Virginia (**us-east-1**), the same region as Supabase, so the database is close.
3. **Capacity:** **Micro** (1 GB RAM), **scale 1**. Check the monthly price shown on the page
   (about USD 10 at the time of writing, paid from your credits).
4. **Set up deployment:** skip it. GitHub does the deploying.
5. **Service name:** `huskies-api` (exactly this) → **Create container service**.
6. Wait until the status says **Ready**. Copy the **Public domain** it shows
   (looks like `https://huskies-api.xxxxxxxx.us-east-1.cs.amazonlightsail.com/`). You'll need it in steps 6 and 7.

If AWS says your **free plan** can't use this service, choose **Upgrade plan**. Your credits still apply.

## 3. Create a deploy-only key for GitHub (5 min)
This key can only upload and deploy containers to Lightsail. It can't touch anything else in your account.

1. Search **IAM** → **Policies** → **Create policy** → **JSON** tab → replace everything with:
   ```json
   {
     "Version": "2012-10-17",
     "Statement": [{
       "Sid": "DeployHuskiesApiToLightsail",
       "Effect": "Allow",
       "Action": [
         "lightsail:CreateContainerServiceRegistryLogin",
         "lightsail:RegisterContainerImage",
         "lightsail:CreateContainerServiceDeployment",
         "lightsail:GetContainerServices",
         "lightsail:GetContainerImages",
         "lightsail:GetContainerServiceDeployments"
       ],
       "Resource": "*"
     }]
   }
   ```
   **Next** → name it `huskies-lightsail-deploy` → **Create policy**.
2. **IAM → Users → Create user** → name `github-deploy-huskies` → leave console access **off** → **Next** →
   **Attach policies directly** → tick `huskies-lightsail-deploy` → **Next** → **Create user**.
3. Open the user → **Security credentials** → **Create access key** →
   **Application running outside AWS** → **Create access key**.
   Keep this page open: the secret is shown **once**. Paste both values into GitHub in step 4,
   then close the page. Don't save them anywhere else.

## 4. Add the settings to GitHub (10 min)
GitHub repo → **Settings** → **Secrets and variables** → **Actions**.

**Secrets** tab → **New repository secret**, one per row. Copy the API values from
Render → `huskies-reconnect-api` → **Environment** (same values, new names):

| Secret name | Value |
|---|---|
| `AWS_ACCESS_KEY_ID` | Access key from step 3 |
| `AWS_SECRET_ACCESS_KEY` | Secret access key from step 3 |
| `API_DATABASE_URL` | Render's `DATABASE_URL` |
| `API_SUPABASE_URL` | Render's `SUPABASE_URL` |
| `API_GEMINI_API_KEY` | Render's `GEMINI_API_KEY` |
| `API_ADMIN_EMAILS` | Render's `ADMIN_EMAILS` |

**Variables** tab → **New repository variable**:

| Variable name | Value |
|---|---|
| `API_CORS_ORIGINS` | Render's `CORS_ORIGINS` |
| `AWS_DEPLOY_ENABLED` | `true` |

(Optional: `AWS_REGION` if not `us-east-1`; `LIGHTSAIL_SERVICE` if you didn't name it `huskies-api`.)

## 5. Deploy (1 click + ~5–10 min)
GitHub → **Actions** → **Deploy API to AWS** → **Run workflow** → **Run workflow**.
When it turns green, its summary shows "API live on AWS: <address>".
From now on, every merge that changes `apps/api` redeploys automatically.

## 6. Check the AWS copy (before switching anything)
```bash
cd apps/api && source .venv/bin/activate
python scripts/predemo_check.py --api https://<your-lightsail-public-domain> --presenter <your NU email>
```
"API awake at … (0.x s)" with no FAIL lines means it's ready. The website is still on Render at this point.

## 7. Switch the website to AWS (after the showcase)
1. Vercel → `huskies-reconnect` project → **Settings** → **Environment Variables** →
   edit `NEXT_PUBLIC_API_URL` → the Lightsail public domain **without** a trailing `/` → **Save**.
2. **Deployments** → latest → **⋯** → **Redeploy**. Wait ~1–2 minutes.
3. Sign in on the live site and click around. Run the step 6 check again without `--api`
   once `predemo_check.py`'s default points at AWS.

**To roll back:** set `NEXT_PUBLIC_API_URL` back to `https://huskies-reconnect-api.onrender.com` and redeploy.

## 8. Clean up (a week later, once AWS has been fine)
- Delete `.github/workflows/keep-awake.yml` (no longer needed).
- Point `API` in `apps/api/scripts/predemo_check.py` at the Lightsail address.
- Suspend the Render service (Render → service → **Settings** → **Suspend**).

## If something goes wrong
- **Workflow says "Missing GitHub settings"**: a name in step 4 is misspelled or empty.
- **"AccessDenied"**: the policy in step 3 isn't attached to the user, or the region doesn't match.
- **Deployment never goes live**: Lightsail → `huskies-api` → **Deployments** → open the latest → **Logs**.
  A database error usually means `API_DATABASE_URL` was pasted with a missing character.
- **Website shows "Couldn't reach the server" after switching**: check `API_CORS_ORIGINS` includes
  `https://huskies-reconnect.vercel.app`, then roll back (step 7) while you fix it.
