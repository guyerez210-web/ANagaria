// Choosing a new password from the link in a Supabase password-reset email.
import { auth, supa } from "./api.js";
import { authError, authModal, footer, header } from "./ui.js";

const main = document.getElementById("main");
// Read before the Supabase library consumes and clears the link.
const linkError = new URLSearchParams(location.hash.slice(1) || location.search).get("error_description");

header();
footer();

function expired(text) {
  main.innerHTML = `<h1>בחירת סיסמה חדשה</h1><div class="alert" role="alert"></div>
    <button class="btn primary" type="button" data-again>לשלוח קישור חדש</button>`;
  main.querySelector(".alert").textContent = text;
  main.querySelector("[data-again]").onclick = () => authModal("login");
}

function form() {
  main.innerHTML = `<h1>בחירת סיסמה חדשה</h1>
    <form class="card" novalidate>
      <div class="field"><label for="r-pass">סיסמה חדשה</label>
        <input id="r-pass" name="password" type="password" dir="ltr" autocomplete="new-password" required minlength="8">
        <span class="help">לפחות 8 תווים</span></div>
      <div class="field"><label for="r-pass2">שוב, לאימות</label>
        <input id="r-pass2" name="again" type="password" dir="ltr" autocomplete="new-password" required minlength="8"></div>
      <p class="alert" role="alert" hidden></p>
      <button class="btn primary" type="submit">שמירת הסיסמה</button>
    </form>`;
  const f = main.querySelector("form"), errBox = f.querySelector(".alert"), submit = f.querySelector("button");
  f.querySelector("input").focus();
  f.addEventListener("submit", async (e) => {
    e.preventDefault();
    const { password, again } = Object.fromEntries(new FormData(f));
    const fail = (text) => { errBox.hidden = false; errBox.textContent = text; };
    if (password.length < 8) return fail("הסיסמה צריכה להכיל לפחות 8 תווים.");
    if (password !== again) return fail("שתי הסיסמאות לא זהות.");
    submit.disabled = true;
    try {
      const { error } = await (await supa()).auth.updateUser({ password });
      if (error) throw error;
      await auth.loadProfile().catch(() => null);
      main.innerHTML = `<h1>הסיסמה עודכנה</h1><p>מעכשיו נכנסים עם הסיסמה החדשה.</p>
        <a class="btn primary" href="account.html">לאזור האישי</a>`;
    } catch (err) {
      fail(authError(err));
      submit.disabled = false;
    }
  });
}

async function start() {
  if (linkError) return expired("הקישור לא תקף או שפג תוקפו. אפשר לבקש קישור חדש.");
  try {
    const sb = await supa();
    const { data } = await sb.auth.getSession();
    if (!data.session) return expired("כדי לבחור סיסמה חדשה צריך להיכנס מהקישור שנשלח במייל. אפשר לבקש קישור חדש.");
    history.replaceState(null, "", location.pathname);
    form();
  } catch (err) {
    expired(err.message);
  }
}

start();
