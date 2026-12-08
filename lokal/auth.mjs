// Private bridge to the local Python server. Only these operations are exposed.
import { betterAuth } from "better-auth";
import { bearer } from "better-auth/plugins";
import { randomBytes } from "node:crypto";
import { createInterface } from "node:readline";

const email = "admin@dapur.example";
const auth = betterAuth({
  baseURL: "http://127.0.0.1:8080",
  secret: randomBytes(32).toString("hex"),
  emailAndPassword: { enabled: true, minPasswordLength: 1 },
  session: { expiresIn: 8 * 60 * 60 },
  plugins: [bearer()],
  logger: { disabled: true },
});
const input = createInterface({ input: process.stdin, terminal: false });
let initialized = false;
for await (const line of input) {
  try {
    const { op, password, token } = JSON.parse(line);
    let result = false;
    if (!initialized && op === "initialize") {
      await auth.api.signUpEmail({ body: { name: "Admin", email, password } });
      initialized = true;
      result = true;
    } else if (initialized && op === "login") {
      result = (await auth.api.signInEmail({ body: { email, password } })).token;
    } else if (initialized && token) {
      const headers = new Headers({ authorization: "Bearer " + token });
      if (op === "session") result = (await auth.api.getSession({ headers }))?.user.email === email;
      if (op === "logout") result = (await auth.api.signOut({ headers })).success;
    }
    console.log(JSON.stringify(result));
  } catch {
    console.log("false");
  }
}
