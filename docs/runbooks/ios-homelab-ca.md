# iOS: trust the homelab CA (and install Grove)

`https://<svc>.lab.home` is signed by the lab CA (`lab-root-ca`, cert-manager,
ADR 0009). An iPhone shows a warning, and a home-screen web app (Grove) won't
load, until the CA is installed **and** fully trusted. Two separate switches.

## 1. Export the CA certificate (laptop)

```bash
kubectl -n cert-manager get secret lab-root-ca -o jsonpath='{.data.ca\.crt}' | base64 -d > lab-root-ca.crt
```

It is the public certificate only (no key). If you already have
`lab-root-ca.crt` from `docs/bootstrap.md`, use that. Print its fingerprint
now and keep it on screen; step 4 compares against it:

```bash
openssl x509 -in lab-root-ca.crt -noout -subject -fingerprint -sha256
```

## 2. Get it onto the iPhone

Why care: the phone will **fully trust** this certificate for every site. A
swapped certificate lets whoever made it read all of the phone's TLS traffic.

- **Preferred: AirDrop** `lab-root-ca.crt` from a Mac (direct, encrypted).
- Otherwise serve it to **Safari** (other browsers don't hand profiles to
  iOS) for as short a time as possible, bound to one address:
  `python -m http.server 8000 --bind <laptop-ip>` in a folder that holds
  only `lab-root-ca.crt`, open `http://<laptop-ip>:8000/lab-root-ca.crt`,
  then stop the server (Ctrl-C) as soon as iOS has it. Plain HTTP can be
  tampered with on the LAN, so the fingerprint check in step 4 is mandatory.

iOS says "Profile Downloaded".

## 3. Install the profile

Settings → General → **VPN & Device Management** → the downloaded profile →
**Install** (passcode, then Install again).

## 4. Check the fingerprint, then enable full trust

1. Settings → General → VPN & Device Management → the installed lab CA
   profile → **More Details** → the certificate → **Fingerprints** →
   SHA-256.
2. Compare it, every byte, with the `openssl` output from step 1. **If it
   differs, stop:** remove the profile (Remove Profile) and start again,
   preferably over AirDrop.
3. Only if it matches: Settings → General → About → **Certificate Trust
   Settings** → turn on full trust for the lab root CA → Continue. This is the
   step people miss.

## 5. Verify

Open `https://grove.lab.home` in Safari: no certificate warning, and it
redirects to `auth.lab.home` to sign in, then lands on **Today**.

## 6. Add Grove to the home screen

In Safari on `https://grove.lab.home`: Share → **Add to Home Screen** → Add.
Open it from the icon; it runs full screen.

**Offline check:** turn on airplane mode, check off a habit, turn airplane
mode off, reopen Grove: the check-off is synced (it shows on another device).

## Troubleshooting

- Warning still shown: step 4 was skipped, or the CA was re-minted (a cluster
  rebuild mints a fresh `lab-root-ca`). Remove the old profile and repeat.
- Home-screen app asks to sign in again: it keeps its own cookies, separate
  from Safari. Sign in once inside the app; the session lasts 30 days
  (Grove's authentik provider, `services/grove/docs/index.md`).
