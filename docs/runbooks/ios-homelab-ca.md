# iOS: trust the homelab CA (and install Grove)

`https://<svc>.lab.home` is signed by the lab CA (`lab-root-ca`, cert-manager,
ADR 0009). An iPhone shows a warning, and a home-screen web app (Grove) won't
load, until the CA is installed **and** fully trusted. Two separate switches.

## 1. Export the CA certificate (laptop)

```bash
kubectl -n cert-manager get secret lab-root-ca -o jsonpath='{.data.ca\.crt}' | base64 -d > lab-root-ca.crt
```

It is the public certificate only (no key), safe to copy around. If you
already have `lab-root-ca.crt` from `docs/bootstrap.md`, use that.

## 2. Get it onto the iPhone

- **AirDrop** `lab-root-ca.crt` from a Mac, or
- serve it and open the URL in **Safari** (other browsers don't hand profiles
  to iOS), e.g. `python -m http.server 8000` in its folder, then
  `http://<laptop-ip>:8000/lab-root-ca.crt`. Stop the server afterwards.

iOS says "Profile Downloaded".

## 3. Install the profile

Settings → General → **VPN & Device Management** → the downloaded profile →
**Install** (passcode, then Install again).

## 4. Enable full trust (the step people miss)

Settings → General → About → **Certificate Trust Settings** → turn on full
trust for the lab root CA → Continue.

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
