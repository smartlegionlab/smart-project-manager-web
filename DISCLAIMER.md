# Disclaimer

This software is provided "as is", without warranty of any kind, express or implied, including but not limited to the warranties of merchantability, fitness for a particular purpose and noninfringement.

The authors and copyright holders are not liable for any claim, damages or other liability, whether in an action of contract, tort or otherwise, arising from, out of or in connection with the software or the use or other dealings in the software.

Operational responsibility remains with the operator of the installation:

- Configure a unique `SECRET_KEY`.
- Use HTTPS and set `SECURE_SSL_REDIRECT=True` for public deployments.
- Protect database backups and credentials.
- Enable email verification and two-factor authentication where the threat model requires them.
- Keep the operating system, Python runtime and dependencies patched.

There is no guarantee of data recovery. Back up the database before upgrades, imports or destructive administrative actions.
