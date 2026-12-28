# The sign-ins, one at a time

Only you can do these. Never paste a key, token or password into a chat, a file or a Sprite. Everything here is free. If a page asks for a card, stop.

## 1. Box, so the vault can read one file
1. Make a **new, free, empty** Box account at https://box.com. Do not use one that already holds files. The connector asks for read and write access to the whole account, so the account itself should hold nothing else.
2. Make a folder named `24 Doors`. Put two files in it, both made by Claude: `pip.csv`, the invented year, and `24-doors-result.html`, an empty page that the vault will replace. Never put your real records there.
3. In the Fly.io dashboard, add the connector **Box**. Continue with Box, sign in to the new account and approve.
4. In the access settings turn **Allow all sprites** off. Set the name prefix `vault` and the label `vault`. Save. After an OAuth sign-in the policy is a separate Save, so check that it stuck.
5. Open each file on box.com. The number at the end of its address is its id. Tell Claude both numbers. They are not secrets.

## 2. Hugging Face, so the elf can think
1. Open https://huggingface.co/settings/tokens/new?ownUserPermissions=inference.serverless.write&tokenType=fineGrained
2. Name it `24-doors-elf`. Tick only **Make calls to Inference Providers**. No repository access. Create it and copy it.
3. In the Fly.io dashboard, open your organization, then **Sprites**, **Connectors**, **Add connector**, **Hugging Face**. Paste the token there and nowhere else. Leave Hub access off.
4. In the access settings turn **Allow all sprites** off. Set the name prefix `elf` and the label `elf`. Save.
5. Tell Claude: "Hugging Face is connected". The connector's id is not a secret, and Claude can read it.

The elf uses `google/gemma-4-31B-it`, an open model, on the credits you already have. Its own counter stops it at 12 calls a day and at an estimated $1 in all. Nothing is bought.

## 3. The policy, so each Sprite reaches only what it needs
The dashboard cannot edit the endpoint lists, so this is two commands on this Mac. They use your Fly.io login and show no key. Claude fills in the ids and shows you both commands, and they run only after your yes. The body replaces the whole policy.

```sh
fly sprites api -o YOUR_ORG /v1/oauth/connections/HF_CONN -X PUT -H 'Content-Type: application/json' -H 'Sprites-Api-Version: 2026-12-01' \
  -d '{"access_policy":{"allow_all":false,"name_prefix":"elf","sprite_labels":["elf"],"allowed_endpoints":["/v1/chat/completions"]}}'

fly sprites api -o YOUR_ORG /v1/oauth/connections/BOX_CONN -X PUT -H 'Content-Type: application/json' -H 'Sprites-Api-Version: 2026-12-01' \
  -d '{"access_policy":{"allow_all":false,"name_prefix":"vault","sprite_labels":["vault"],"allowed_endpoints":["/2.0/files/CSV_ID/content","/upload/files/RESULT_ID/content"]}}'
```

| Connector | Sprite | Endpoints it may call |
|---|---|---|
| Hugging Face | `elf` | `/v1/chat/completions` |
| Box | `vault` | `/2.0/files/CSV_ID/content` to read, `/upload/files/RESULT_ID/content` to replace |

Two honest limits of the Box list:
- It names paths, not methods. Reading and writing are different paths, so the vault cannot overwrite the CSV: we tried, and got a 403.
- It names the result file, not the folder. To upload a new file, the vault would need `/upload/files/content`, and there the folder is named inside the request, where the list cannot see it. That would open every folder in the account. So you make the empty result page once, and the vault only replaces it.

## 4. Vault network rule
The vault has no internet: `{"rules":[{"domain":"*","action":"deny"}]}`. The gateway follows Box's redirect itself, so this rule works unchanged. Tested on December 28.

## Good to know
- Box sign-ins lapse after 60 days without use. A weekly run keeps it alive.

## Later, if you want them
Pinecone and Deepgram. Nothing here needs them, and the page says "not connected yet".
