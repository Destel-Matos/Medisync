import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";

const destino = path.resolve("../evidencias/semana5/capturas");
fs.mkdirSync(destino, { recursive: true });

const baseURL = "http://127.0.0.1:8000";

const perfiles = [
  {
    nombre: "paciente",
    email: process.env.MEDISYNC_PACIENTE_EMAIL,
    password: process.env.MEDISYNC_PACIENTE_PASSWORD,
    rol: "PACIENTE",
    paginas: ["Resumen", "Citas", "Médicos"]
  },
  {
    nombre: "medico",
    email: process.env.MEDISYNC_MEDICO_EMAIL,
    password: process.env.MEDISYNC_MEDICO_PASSWORD,
    rol: "MEDICO",
    paginas: ["Resumen", "Citas"]
  },
  {
    nombre: "administrador",
    email: process.env.MEDISYNC_ADMIN_EMAIL,
    password: process.env.MEDISYNC_ADMIN_PASSWORD,
    rol: "ADMIN",
    paginas: [
      "Resumen",
      "Citas",
      "Médicos",
      "Pacientes",
      "Expedientes",
      "Configuración"
    ]
  }
];

for (const perfil of perfiles) {
  if (!perfil.email || !perfil.password) {
    throw new Error(`Faltan credenciales del perfil ${perfil.nombre}.`);
  }
}

const browser = await chromium.launch({
  headless: true,
  executablePath: "/usr/bin/chromium",
  args: ["--no-sandbox", "--disable-dev-shm-usage"]
});

try {
  for (const perfil of perfiles) {
    console.log(`\n=== PERFIL: ${perfil.nombre.toUpperCase()} ===`);

    const context = await browser.newContext({
      viewport: { width: 1440, height: 1000 },
      deviceScaleFactor: 1
    });

    const page = await context.newPage();

    page.on("pageerror", error => {
      console.error("Error de página:", error.message);
    });

    await page.goto(baseURL, {
      waitUntil: "domcontentloaded",
      timeout: 60000
    });

    await page.getByLabel("Correo electrónico").fill(perfil.email);
    await page.getByLabel("Contraseña").fill(perfil.password);

    await page.getByRole("button", {
      name: "Iniciar sesión"
    }).click();

    await page.waitForFunction(
      () => Boolean(sessionStorage.getItem("medisync_token")),
      { timeout: 30000 }
    );

    await page.locator(".content").waitFor({
      state: "visible",
      timeout: 30000
    });

    const usuario = await page.evaluate(() => {
      return JSON.parse(sessionStorage.getItem("medisync_user") || "{}");
    });

    if (usuario.rol !== perfil.rol) {
      throw new Error(
        `Rol incorrecto para ${perfil.nombre}: ${usuario.rol}`
      );
    }

    console.log(`Sesión iniciada: ${usuario.rol}`);

    for (const pagina of perfil.paginas) {
      const opcion = page.locator("nav button")
        .filter({ hasText: pagina })
        .first();

      await opcion.waitFor({ state: "visible", timeout: 15000 });
      await opcion.click();

      await page.waitForTimeout(1200);

      const archivo = `${perfil.nombre}_${pagina
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .toLowerCase()}.png`;

      await page.screenshot({
        path: path.join(destino, archivo),
        fullPage: true
      });

      console.log(`Captura guardada: ${archivo}`);
    }

    await context.close();
  }

  console.log("\nTodas las capturas finalizaron correctamente.");

} catch (error) {
  console.error("\nError durante la captura:", error.message);
  process.exitCode = 1;
} finally {
  await browser.close();
}
