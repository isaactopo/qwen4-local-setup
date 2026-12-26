// Qwen4: app de la barra de menús para arrancar, parar y vigilar el servidor local de Qwen4 (llama.cpp, puerto 8091).
// Usa los scripts de ~/models: servir-qwen4.sh, despejar-mac.sh y ajustar-contexto.py.
// Compilar: bash ~/models/app-menu/construir.sh
// Capturar el panel sin abrirlo: Qwen4 --captura salida.png [parado|cargando|listo|trabajando]
import SwiftUI
import AppKit
import ServiceManagement

let RAIZ = NSHomeDirectory() + "/models"

// Los dos motores que sirven el mismo modelo. Solo cabe uno en memoria a la vez.
enum Motor: String, CaseIterable {
    case llamacpp, splash
    var puerto: Int { 8091 }      // los dos motores comparten puerto y nombre de modelo (qwen4)
    var nombre: String { self == .llamacpp ? "llama.cpp" : "Splash" }
    var registro: String { self == .llamacpp ? RAIZ + "/qwen4.log" : RAIZ + "/splash/splash.log" }
    // llama.cpp tiene un script por modelo: servir-qwen4-ora.sh (Ora) y servir-qwen4.sh (ISTA, si está instalado).
    func guion(_ modelo: String) -> String {
        self == .splash ? RAIZ + "/splash/servir-splash.sh" : (modelo == "ista" ? RAIZ + "/servir-qwen4.sh" : RAIZ + "/servir-qwen4-ora.sh")
    }
}
let MODELOS = [Opcion(valor: "ora", nombre: "Ora 3.5bpw", nota: "The daily model"),
               Opcion(valor: "ista", nombre: "ISTA IQ3_XXS", nota: "The previous model, same settings")]
func nombreModelo(_ m: String?) -> String { m == "ora26" ? "Ora 2.6bpw" : (m == "ista" ? "ISTA IQ3_XXS" : "Ora 3.5bpw") }
// ISTA se retiró el 10 de diciembre de 2026: su opción solo aparece si el troncal vuelve a estar en su carpeta
// (ver ~/models/CONFIG-ISTA.md).
func istaInstalado() -> Bool {
    FileManager.default.fileExists(atPath: RAIZ + "/gguf/Qwen4-35B-A3B-ISTA-GSQ-RCO/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf")
}
func ora26Instalado() -> Bool {
    FileManager.default.fileExists(atPath: RAIZ + "/gguf/Qwen4-35B-A3B-Ora-26bpw/Qwen4-35B-A3B-Ora-2.6bpw-00001-of-00002.gguf")
}
func modelosDisponibles() -> [Opcion] { MODELOS.filter { ($0.valor != "ista" || istaInstalado()) && ($0.valor != "ora26" || ora26Instalado()) } }
let MOTORES = [Opcion(valor: "llamacpp", nombre: "llama.cpp", nota: "The fallback engine. Same port and model name as Splash"),
               Opcion(valor: "splash", nombre: "Splash", nota: "The daily engine: faster. Clients see the same model")]

enum Estado: String { case parado, cargando, listo, trabajando }

struct Opcion: Hashable { let valor: String; let nombre: String; let nota: String }
let CONTEXTOS = [Opcion(valor: "32768", nombre: "32K", nota: "Not tested with this model"),
                 Opcion(valor: "65536", nombre: "64K", nota: "Recommended: vision on the GPU, about 8 s per image"),
                 Opcion(valor: "98304", nombre: "96K", nota: "Not tested; vision moves to the CPU"),
                 Opcion(valor: "131072", nombre: "128K", nota: "Tight on memory: close everything else. Vision on CPU, ~20 s"),
                 Opcion(valor: "196608", nombre: "192K", nota: "Tested 20 Dec; KV spills to SSD"),
                 Opcion(valor: "262144", nombre: "256K", nota: "Tested 20 Dec; KV spills to SSD")]
let ESFUERZOS = [Opcion(valor: "off", nombre: "Off", nota: "Never reasons, whatever the client asks for"),
                 Opcion(valor: "low", nombre: "Low", nota: "Short reasoning by default"),
                 Opcion(valor: "high", nombre: "High", nota: "The default"),
                 Opcion(valor: "xhigh", nombre: "Xhigh", nota: "Long reasoning by default")]

func formatoTamano(_ kb: Double) -> String {
    if kb < 1024 { return "Empty" }
    let gb = kb / 1_048_576
    if gb < 1 { return String(format: "%.0f MB", kb / 1024) }
    return String(format: gb < 10 ? "%.1f GB" : "%.0f GB", gb)
}

func contextoCorto(_ n: Int) -> String { n % 1024 == 0 ? "\(n / 1024)K" : "\(n)" }
func decimal(_ x: Double) -> String { String(format: "%.1f", x) }

func ejecutar(_ orden: String) async -> (Int32, String) {
    await withCheckedContinuation { c in
        DispatchQueue.global().async {
            let p = Process()
            p.executableURL = URL(fileURLWithPath: "/bin/bash")
            p.arguments = ["-c", orden]
            var env = ProcessInfo.processInfo.environment
            env["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin"
            p.environment = env
            // La salida va a un archivo temporal y no a una tubería: un proceso que se queda en segundo plano
            // (el servidor) heredaría la tubería y la lectura no terminaría nunca.
            let ruta = NSTemporaryDirectory() + "qwen4menu-" + UUID().uuidString + ".txt"
            FileManager.default.createFile(atPath: ruta, contents: nil)
            guard let salida = FileHandle(forWritingAtPath: ruta) else { c.resume(returning: (-1, "no temporary file")); return }
            p.standardOutput = salida; p.standardError = salida
            p.standardInput = FileHandle.nullDevice
            do { try p.run() } catch { c.resume(returning: (-1, "\(error)")); return }
            p.waitUntilExit()
            try? salida.close()
            let datos = FileManager.default.contents(atPath: ruta) ?? Data()
            try? FileManager.default.removeItem(atPath: ruta)
            c.resume(returning: (p.terminationStatus, String(decoding: datos, as: UTF8.self)))
        }
    }
}

func ordenArrancar(_ variables: String, _ motor: Motor = .llamacpp) -> String {
    let modelo = motor == .llamacpp ? "ora" : (variables.contains("MODELO=ora26") ? "ora26" : (variables.contains("MODELO=ista") ? "ista" : "ora"))
    return "cd \"\(RAIZ)\" && \(variables) nohup bash \"\(motor.guion(modelo))\" > \"\(motor.registro)\" 2>&1 < /dev/null &"
}
func ordenParar(_ motor: Motor = .llamacpp) -> String { "bash \"\(motor.guion("ora"))\" parar" }

func pedir(_ ruta: String, _ puerto: Int = 8091) async -> (Int, Data?) {
    var r = URLRequest(url: URL(string: "http://127.0.0.1:\(puerto)\(ruta)")!)
    r.timeoutInterval = 2
    do {
        let (d, resp) = try await URLSession.shared.data(for: r)
        return ((resp as? HTTPURLResponse)?.statusCode ?? 0, d)
    } catch { return (0, nil) }
}

func memoriaLibre() -> Int {
    var v: Int32 = 0; var t = MemoryLayout<Int32>.size
    sysctlbyname("kern.memorystatus_level", &v, &t, nil, 0)
    return Int(v)
}

func swapGB() -> Double {
    var x = xsw_usage(); var t = MemoryLayout<xsw_usage>.size
    sysctlbyname("vm.swapusage", &x, &t, nil, 0)
    return Double(x.xsu_used) / 1_073_741_824
}

struct Lectura {
    var estado: Estado = .parado
    var ctx: Int? = nil
    var esfuerzo: String? = nil
    var vision: Bool? = nil
    var visionGPU: Bool? = nil
    var spec: Bool? = nil
    var quant: String? = nil
    var motor: Motor? = nil        // el motor que está en marcha
    var modelo: String? = nil      // "ora" o "ista"
    var memoria = 0
    var swap = 0.0
    var enMarcha: Bool { estado == .listo || estado == .trabajando }
}

func pidEscucha(_ puerto: Int) async -> String {
    let (_, pid) = await ejecutar("lsof -nP -iTCP:\(puerto) -sTCP:LISTEN -t | head -1")
    return pid.trimmingCharacters(in: .whitespacesAndNewlines)
}

func leer(arrancandoDesde: Date?) async -> Lectura {
    var l = Lectura()
    l.memoria = memoriaLibre(); l.swap = swapGB()
    // Un solo puerto: el motor se distingue por el proceso que escucha.
    let p0 = await pidEscucha(Motor.llamacpp.puerto)
    let o0 = p0.isEmpty ? "" : (await ejecutar("ps -o command= -p \(p0)")).1
    let esSplash = o0.contains("server.server") || o0.contains("/models/splash/")
    let pLlama = esSplash ? "" : p0
    let pSplash = esSplash ? p0 : ""
    if pLlama.isEmpty && pSplash.isEmpty {
        if let d = arrancandoDesde, Date().timeIntervalSince(d) < 180 { l.estado = .cargando }
        return l
    }
    if !pSplash.isEmpty { return await leerSplash(l, pSplash) }
    let p = pLlama
    l.motor = .llamacpp
    let (_, orden) = await ejecutar("ps -o command= -p \(p)")
    if let m = orden.range(of: #"--ctx-size (\d+)"#, options: .regularExpression) {
        l.ctx = Int(orden[m].split(separator: " ")[1])
    }
    if orden.contains("--reasoning off") { l.esfuerzo = "off" }
    else if let m = orden.range(of: #"reasoning_effort\\?"\s*:\s*\\?"([a-z]+)"#, options: .regularExpression) {
        l.esfuerzo = String(orden[m]).components(separatedBy: CharacterSet.letters.inverted).filter { !$0.isEmpty }.last
    }
    l.modelo = orden.contains("2.6bpw") ? "ora26" : (orden.contains("Ora-3.5bpw") ? "ora" : "ista")
    l.vision = orden.contains("--mmproj ")
    l.visionGPU = orden.contains("--mmproj ") && !orden.contains("--no-mmproj-offload")
    l.spec = orden.contains("--spec-type")
    if let m = orden.range(of: #"IQ\d_[A-Z]+"#, options: .regularExpression) { l.quant = String(orden[m]) }
    let (cod, _) = await pedir("/health")
    if cod != 200 { l.estado = .cargando; return l }
    l.estado = .listo
    if case (200, let d?) = await pedir("/slots"),
       let lista = try? JSONSerialization.jsonObject(with: d) as? [[String: Any]],
       lista.contains(where: { ($0["is_processing"] as? Bool) == true }) {
        l.estado = .trabajando
    }
    if case (200, let d?) = await pedir("/props"),
       let o = try? JSONSerialization.jsonObject(with: d) as? [String: Any],
       let g = o["default_generation_settings"] as? [String: Any], let n = g["n_ctx"] as? Int {
        l.ctx = n
    }
    return l
}

// Splash: las opciones salen de la orden del servidor y el estado de /ready y /status.
func leerSplash(_ base: Lectura, _ pid: String) async -> Lectura {
    var l = base
    l.motor = .splash
    let puerto = Motor.splash.puerto
    let (_, orden) = await ejecutar("ps -o command= -p \(pid)")
    func valor(_ opcion: String) -> String? {
        guard let m = orden.range(of: opcion + #"[= ]([^ \n]+)"#, options: .regularExpression) else { return nil }
        return String(orden[m]).trimmingCharacters(in: .whitespacesAndNewlines).components(separatedBy: CharacterSet(charactersIn: "= ")).last
    }
    if let c = valor("--max-context") { l.ctx = Int(c) }
    if let e = valor("--reasoning-effort") { l.esfuerzo = (e == "none" || e == "off") ? "off" : e }
    else if let e = valor("--default-reasoning-effort") { l.esfuerzo = e }
    if let m = orden.range(of: #"IQ\d_[A-Z]+"#, options: .regularExpression) { l.quant = String(orden[m]) }
    l.modelo = orden.contains("2.6bpw") ? "ora26" : (orden.contains("Ora-GGUF") ? "ora" : "ista")
    l.spec = true          // el borrador DFlash2 va siempre
    let (cod, _) = await pedir("/ready", puerto)
    if cod != 200 { l.estado = .cargando; return l }
    l.estado = .listo
    if case (200, let d?) = await pedir("/status", puerto),
       let o = try? JSONSerialization.jsonObject(with: d) as? [String: Any] {
        if let n = o["maximum_context_tokens"] as? Int { l.ctx = n }
        if let v = o["vision"] as? Bool { l.vision = v; l.visionGPU = v }
        if let s = o["scheduler"] as? [String: Any] {
            let activas = ["queued", "prefilling", "decoding", "waiting_resources", "waiting_prefix"].reduce(0) { $0 + ((s[$1] as? Int) ?? 0) }
            if activas > 0 { l.estado = .trabajando }
        }
    }
    return l
}

@MainActor
final class Servidor: ObservableObject {
    @Published var lectura = Lectura()
    @Published var aviso: String? = nil
    @Published var ocupado: String? = nil
    @Published var modeloElegido: String { didSet { if guardar { UserDefaults.standard.set(modeloElegido, forKey: "modelo") } } }
    @Published var motorElegido: String { didSet { if guardar { UserDefaults.standard.set(motorElegido, forKey: "motor") } } }
    @Published var ctxElegido: String { didSet { if guardar { UserDefaults.standard.set(ctxElegido, forKey: "ctx") } } }
    @Published var esfuerzoElegido: String { didSet { if guardar { UserDefaults.standard.set(esfuerzoElegido, forKey: "esfuerzo") } } }
    @Published var visionElegida: Bool { didSet { if guardar { UserDefaults.standard.set(visionElegida, forKey: "vision") } } }
    @Published var specElegida: Bool { didSet { if guardar { UserDefaults.standard.set(specElegida, forKey: "spec") } } }
    @Published var alIniciar = SMAppService.mainApp.status == .enabled
    @Published var tamCache: String? = nil        // lo que ocupa la caché de prefijos del diario, ya formateado
    @Published var versionSplash: String? = nil   // la versión a la que apunta el lanzador del diario
    private var vueltasCache = 0
    private var arrancandoDesde: Date? = nil
    private var primeraLectura = true
    private var reloj: Timer? = nil
    private let guardar: Bool

    init(simulada: Lectura? = nil) {
        guardar = simulada == nil
        let u = UserDefaults.standard
        modeloElegido = u.string(forKey: "modelo") ?? "ora"
        motorElegido = u.string(forKey: "motor") ?? "splash"
        ctxElegido = u.string(forKey: "ctx") ?? "65536"
        esfuerzoElegido = u.string(forKey: "esfuerzo") ?? "high"
        visionElegida = u.object(forKey: "vision") as? Bool ?? true
        specElegida = u.object(forKey: "spec") as? Bool ?? true
        if !MODELOS.contains(where: { $0.valor == modeloElegido }) { modeloElegido = "ora" }
        if let s = simulada {
            lectura = s; versionSplash = leerVersionSplash()
            // En la captura no hay refresco: se mide la caché de forma síncrona.
            let pr = Process(); pr.executableURL = URL(fileURLWithPath: "/usr/bin/du"); pr.arguments = ["-sk", RAIZ + "/splash/prefix-cache"]
            let tubo = Pipe(); pr.standardOutput = tubo; pr.standardError = FileHandle.nullDevice
            if (try? pr.run()) != nil { pr.waitUntilExit()
                let txt = String(decoding: tubo.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self)
                if let k = Double(txt.split(separator: "\t").first ?? "") { tamCache = formatoTamano(k) } }
            return
        }
        reloj = Timer.scheduledTimer(withTimeInterval: 3, repeats: true) { [weak self] _ in
            Task { @MainActor in await self?.refrescar() }
        }
        Task { await refrescar() }
    }

    func refrescar() async {
        let l = await leer(arrancandoDesde: arrancandoDesde)
        if l.enMarcha { arrancandoDesde = nil }
        // Al abrir la app con el servidor ya en marcha, las opciones elegidas pasan a ser las suyas.
        if primeraLectura, l.estado != .parado {
            if let m = l.motor { motorElegido = m.rawValue }
            if let mo = l.modelo { modeloElegido = mo }
            if let c = l.ctx { ctxElegido = String(c) }
            if let e = l.esfuerzo { esfuerzoElegido = e }
            if let v = l.vision { visionElegida = v }
            if let s = l.spec, l.motor == .llamacpp { specElegida = s }
        }
        if modeloElegido == "ista" && !istaInstalado() && l.modelo != "ista" { modeloElegido = "ora" }
        if modeloElegido == "ora26" && !ora26Instalado() && l.modelo != "ora26" { modeloElegido = "ora" }
        if l.estado != .cargando { primeraLectura = false }
        lectura = l
        versionSplash = leerVersionSplash()
        if vueltasCache % 5 == 0 { await medirCache() }
        vueltasCache += 1
    }

    // La versión sale de la carpeta a la que apunta el lanzador (~/models/splash/splash), que es lo que arranca el diario.
    func leerVersionSplash() -> String? {
        guard let texto = try? String(contentsOfFile: RAIZ + "/splash/splash", encoding: .utf8),
              let r = texto.range(of: #"splash-([0-9]+\.[0-9]+\.[0-9]+)-arm64"#, options: .regularExpression) else { return nil }
        return String(texto[r]).replacingOccurrences(of: "splash-", with: "").replacingOccurrences(of: "-arm64", with: "")
    }

    func medirCache() async {
        let (_, kb) = await ejecutar("du -sk \"\(RAIZ)/splash/prefix-cache\" 2>/dev/null | cut -f1")
        guard let k = Double(kb.trimmingCharacters(in: .whitespacesAndNewlines)) else { tamCache = nil; return }
        tamCache = formatoTamano(k)
    }

    var motor: Motor { Motor(rawValue: motorElegido) ?? .llamacpp }

    var variables: String {
        var v = "CTX=\(ctxElegido) ESFUERZO=\(esfuerzoElegido)"
        if motor == .splash { v += " MODELO=\(modeloElegido)" }
        if !visionElegida { v += " VISION=0" }
        if !specElegida && motor == .llamacpp { v += " SPEC_N=0" }
        return v
    }

    var difiere: Bool {
        guard lectura.enMarcha else { return false }
        return (lectura.motor ?? motor) != motor
            || (lectura.modelo ?? modeloElegido) != (motor == .splash ? modeloElegido : "ora")
            || (lectura.ctx.map { String($0) } ?? ctxElegido) != ctxElegido
            || (lectura.esfuerzo ?? esfuerzoElegido) != esfuerzoElegido
            || (lectura.vision ?? visionElegida) != visionElegida
            || (motor == .llamacpp && (lectura.spec ?? specElegida) != specElegida)
    }

    func hacer(_ que: String, _ tarea: @escaping () async -> Void) {
        guard ocupado == nil else { return }
        ocupado = que
        Task { await tarea(); ocupado = nil }
    }

    func arrancar() async {
        aviso = nil
        let (cod, salida) = await ejecutar(ordenArrancar(variables, motor))
        if cod != 0 { aviso = "Could not start: \(salida.prefix(200))"; return }
        arrancandoDesde = Date()
        lectura.estado = .cargando
        try? await Task.sleep(nanoseconds: 4_000_000_000)
        await refrescar()
        if lectura.estado == .parado {
            let (_, reg) = await ejecutar("tail -5 \"\(motor.registro)\"")
            aviso = "It did not start. End of the log: \(reg.suffix(300))"
        }
    }

    func parar() async {
        aviso = nil
        // Para el motor que esté en marcha, sea o no el elegido.
        let (cod, salida) = await ejecutar(ordenParar(lectura.motor ?? motor))
        if cod != 0 { aviso = salida.trimmingCharacters(in: .whitespacesAndNewlines) }
        arrancandoDesde = nil
        await refrescar()
    }

    func reiniciar() async {
        if lectura.estado == .trabajando && !confirmar("Qwen4 is answering a request",
            "If you restart it now, that answer is lost and the next turn re-reads the whole conversation.") { return }
        await parar()
        try? await Task.sleep(nanoseconds: 2_000_000_000)
        await arrancar()
    }

    func pararConAviso() async {
        if lectura.estado == .trabajando && !confirmar("Qwen4 is answering a request",
            "If you stop it now, that answer is lost.") { return }
        await parar()
    }

    func despejarYArrancar() async {
        guard confirmar("Free up the Mac and start Qwen4",
            "This quits every app with a window (including OpenCode, Rex and the browsers) as Cmd+Q would, plus the OpenCode service and the Rex server. Herd, Finder and Terminal stay open. Then Qwen4 starts on \(motor.nombre) with: \(variables)") else { return }
        if lectura.estado != .parado { await parar() }
        let (_, salida) = await ejecutar("cd \"\(RAIZ)\" && \(variables) bash despejar-mac.sh cerrar \(motor == .splash ? "splash" : "qwen4")")
        aviso = salida.components(separatedBy: "\n").last(where: { !$0.isEmpty })
        arrancandoDesde = Date()
    }

    func borrarCache() async {
        let carpeta = RAIZ + "/splash/prefix-cache"
        let (_, tam) = await ejecutar("du -sh \"\(carpeta)\" 2>/dev/null | cut -f1")
        let t = tam.trimmingCharacters(in: .whitespacesAndNewlines)
        if t.isEmpty { mostrar("Prefix cache", "There is no cache to clear."); return }
        guard confirmar("Clear Splash's prefix cache (\(t))",
            "The next long conversation re-reads its whole prompt once, from 25 s to a few minutes; after that Splash refills the cache on its own.") else { return }
        let (codigo, salida) = await ejecutar("bash \"\(RAIZ)/limpiar-cache-splash.sh\" --all")
        await medirCache()
        if codigo == 0 {
            mostrar("Cache cleared", "Freed \(t).")
        } else {
            mostrar("Cache not cleared", salida.trimmingCharacters(in: .whitespacesAndNewlines))
        }
    }

    func ajustarContexto() async {
        let (_, salida) = await ejecutar("/usr/bin/python3 -I \"\(RAIZ)/ajustar-contexto.py\"")
        mostrar("Client context", salida.trimmingCharacters(in: .whitespacesAndNewlines))
    }

    func cambiarAlIniciar(_ si: Bool) {
        do {
            if si { try SMAppService.mainApp.register() } else { try SMAppService.mainApp.unregister() }
        } catch { mostrar("Open at login", "Could not change it: \(error.localizedDescription)") }
        alIniciar = SMAppService.mainApp.status == .enabled
    }

    func confirmar(_ titulo: String, _ texto: String) -> Bool {
        NSApp.activate(ignoringOtherApps: true)
        let a = NSAlert(); a.messageText = titulo; a.informativeText = texto
        a.addButton(withTitle: "Continue"); a.addButton(withTitle: "Cancel")
        return a.runModal() == .alertFirstButtonReturn
    }

    func mostrar(_ titulo: String, _ texto: String) {
        NSApp.activate(ignoringOtherApps: true)
        let a = NSAlert(); a.messageText = titulo; a.informativeText = texto; a.runModal()
    }
}

// MARK: - Diseño

enum Tema {
    static let fondo = Color(red: 0.085, green: 0.09, blue: 0.105)
    static let tarjeta = Color.white.opacity(0.055)
    static let borde = Color.white.opacity(0.09)
    static let tenue = Color.white.opacity(0.55)
    static let muyTenue = Color.white.opacity(0.36)
    static let verde = Color(red: 0.20, green: 0.84, blue: 0.47)
    static let rojo = Color(red: 1.0, green: 0.33, blue: 0.33)
    static let ambar = Color(red: 1.0, green: 0.72, blue: 0.22)
    static let gris = Color.white.opacity(0.25)
    static let acento = Color(red: 0.49, green: 0.47, blue: 1.0)
}

func colorEstado(_ e: Estado) -> Color {
    switch e {
    case .parado: return Tema.rojo
    case .cargando: return Tema.ambar
    case .listo, .trabajando: return Tema.verde
    }
}

func nombreEstado(_ e: Estado) -> String {
    switch e {
    case .parado: return "Stopped"
    case .cargando: return "Loading"
    case .listo: return "Running"
    case .trabajando: return "Answering"
    }
}

struct Punto: View {
    let color: Color
    var late = false
    var tam: CGFloat = 8
    @State private var onda = false
    var body: some View {
        ZStack {
            if late {
                Circle().stroke(color.opacity(0.7), lineWidth: 1.5)
                    .frame(width: tam, height: tam)
                    .scaleEffect(onda ? 2.6 : 1).opacity(onda ? 0 : 0.9)
                    .onAppear { withAnimation(.easeOut(duration: 1.3).repeatForever(autoreverses: false)) { onda = true } }
            }
            Circle().fill(color).frame(width: tam, height: tam).shadow(color: color.opacity(0.8), radius: 4)
        }
        .frame(width: tam * 1.6, height: tam * 1.6)
    }
}

struct Tarjeta<C: View>: View {
    @ViewBuilder var contenido: C
    var body: some View {
        contenido
            .background(RoundedRectangle(cornerRadius: 12, style: .continuous).fill(Tema.tarjeta))
            .overlay(RoundedRectangle(cornerRadius: 12, style: .continuous).stroke(Tema.borde, lineWidth: 1))
    }
}

struct Dato: View {
    let icono: String, titulo: String, valor: String
    var color: Color = .white
    var fraccion: Double? = nil
    var body: some View {
        Tarjeta {
            VStack(alignment: .leading, spacing: 5) {
                HStack(spacing: 5) {
                    Image(systemName: icono).font(.system(size: 10, weight: .semibold))
                    Text(titulo.uppercased()).font(.system(size: 9, weight: .semibold)).tracking(0.6)
                }.foregroundStyle(Tema.muyTenue)
                Text(valor).font(.system(size: 19, weight: .semibold, design: .rounded)).foregroundStyle(color)
                    .lineLimit(1).fixedSize()
                GeometryReader { g in
                    ZStack(alignment: .leading) {
                        Capsule().fill(Color.white.opacity(0.08))
                        Capsule().fill(color.opacity(0.9)).frame(width: max(3, g.size.width * min(1, max(0, fraccion ?? 0))))
                            .opacity(fraccion == nil ? 0 : 1)
                    }
                }.frame(height: 3)
            }
            .padding(.horizontal, 11).padding(.vertical, 10)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }
}

struct Segmentos: View {
    let opciones: [Opcion]
    @Binding var elegido: String
    var activo: String? = nil      // el valor que usa el servidor en marcha
    var body: some View {
        HStack(spacing: 3) {
            ForEach(opciones, id: \.self) { o in
                let sel = o.valor == elegido
                Button { withAnimation(.easeOut(duration: 0.15)) { elegido = o.valor } } label: {
                    HStack(spacing: 5) {
                        if activo == o.valor { Circle().fill(Tema.verde).frame(width: 5, height: 5) }
                        Text(o.nombre).font(.system(size: 12, weight: sel ? .semibold : .medium))
                    }
                    .foregroundStyle(sel ? Color.white : Tema.tenue)
                    .frame(maxWidth: .infinity).frame(height: 26)
                    .background(RoundedRectangle(cornerRadius: 7, style: .continuous)
                        .fill(sel ? Color.white.opacity(0.16) : Color.clear))
                    .contentShape(Rectangle())
                }.buttonStyle(.plain)
            }
        }
        .padding(3)
        .background(RoundedRectangle(cornerRadius: 10, style: .continuous).fill(Color.black.opacity(0.28)))
        .overlay(RoundedRectangle(cornerRadius: 10, style: .continuous).stroke(Tema.borde, lineWidth: 1))
    }
}

struct Interruptor: View {
    @Binding var activo: Bool
    var body: some View {
        Button { withAnimation(.spring(response: 0.25, dampingFraction: 0.8)) { activo.toggle() } } label: {
            ZStack(alignment: activo ? .trailing : .leading) {
                Capsule().fill(activo ? Tema.verde : Color.white.opacity(0.16)).frame(width: 34, height: 20)
                Circle().fill(.white).frame(width: 16, height: 16).padding(2).shadow(color: .black.opacity(0.3), radius: 1, y: 1)
            }
        }.buttonStyle(.plain)
    }
}

struct Fila: View {
    let icono: String, titulo: String, nota: String
    let punto: Color
    @Binding var activo: Bool
    var body: some View {
        HStack(spacing: 10) {
            Image(systemName: icono).font(.system(size: 13, weight: .medium)).foregroundStyle(.white.opacity(0.85))
                .frame(width: 28, height: 28)
                .background(RoundedRectangle(cornerRadius: 8, style: .continuous).fill(Color.white.opacity(0.08)))
            VStack(alignment: .leading, spacing: 1) {
                HStack(spacing: 6) {
                    Text(titulo).font(.system(size: 12.5, weight: .medium)).foregroundStyle(.white)
                    Circle().fill(punto).frame(width: 6, height: 6)
                }
                Text(nota).font(.system(size: 10.5)).foregroundStyle(Tema.muyTenue).lineLimit(1)
            }
            Spacer(minLength: 4)
            Interruptor(activo: $activo)
        }
        .padding(.horizontal, 10).padding(.vertical, 8)
    }
}

struct Etiqueta: View {
    let icono: String, texto: String
    var body: some View {
        HStack(spacing: 5) {
            Image(systemName: icono).font(.system(size: 10, weight: .semibold))
            Text(texto.uppercased()).font(.system(size: 9.5, weight: .semibold)).tracking(0.7)
        }.foregroundStyle(Tema.muyTenue)
    }
}

struct BotonGrande: View {
    let icono: String, titulo: String
    let color: Color
    var relleno = true
    var tinta = Color.black.opacity(0.85)
    var desactivado = false
    let accion: () -> Void
    @State private var encima = false
    var body: some View {
        Button(action: accion) {
            HStack(spacing: 7) {
                Image(systemName: icono).font(.system(size: 12, weight: .bold))
                Text(titulo).font(.system(size: 13, weight: .semibold)).lineLimit(1).minimumScaleFactor(0.8)
            }
            .foregroundStyle(relleno ? tinta : color)
            .frame(maxWidth: .infinity).frame(height: 36)
            .background(RoundedRectangle(cornerRadius: 10, style: .continuous)
                .fill(relleno ? color.opacity(encima ? 1 : 0.92) : color.opacity(encima ? 0.22 : 0.14)))
            .overlay(RoundedRectangle(cornerRadius: 10, style: .continuous).stroke(color.opacity(relleno ? 0 : 0.35), lineWidth: 1))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain).disabled(desactivado).opacity(desactivado ? 0.45 : 1)
        .onHover { encima = $0 }
    }
}

struct BotonPie: View {
    let icono: String, titulo: String
    var marcado = false
    var desactivado = false
    let accion: () -> Void
    @State private var encima = false
    var body: some View {
        Button(action: accion) {
            VStack(spacing: 4) {
                Image(systemName: icono).font(.system(size: 14, weight: .medium)).frame(height: 17)
                Text(titulo).font(.system(size: 9.5, weight: .medium)).lineLimit(1)
            }
            .foregroundStyle(marcado ? Tema.verde : (encima ? Color.white : Tema.tenue))
            .frame(maxWidth: .infinity).padding(.vertical, 7)
            .background(RoundedRectangle(cornerRadius: 9, style: .continuous).fill(Color.white.opacity(encima ? 0.08 : 0)))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain).disabled(desactivado).opacity(desactivado ? 0.35 : 1)
        .onHover { encima = $0 }
    }
}

struct Aviso: View {
    let icono: String, texto: String, color: Color
    var body: some View {
        HStack(alignment: .top, spacing: 8) {
            Image(systemName: icono).font(.system(size: 12, weight: .semibold)).foregroundStyle(color).padding(.top, 1)
            Text(texto).font(.system(size: 11)).foregroundStyle(.white.opacity(0.85))
                .fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: 0)
        }
        .padding(10)
        .background(RoundedRectangle(cornerRadius: 10, style: .continuous).fill(color.opacity(0.12)))
        .overlay(RoundedRectangle(cornerRadius: 10, style: .continuous).stroke(color.opacity(0.3), lineWidth: 1))
    }
}

struct Panel: View {
    @ObservedObject var s: Servidor

    var l: Lectura { s.lectura }

    func nombreMotor(_ m: Motor) -> String {
        guard m == .splash, let v = s.versionSplash else { return m.nombre }
        return "Splash \(v)"
    }

    var subtitulo: String {
        switch l.estado {
        case .parado: return "\(nombreModelo(s.motor == .splash ? s.modeloElegido : "ora")) · \(nombreMotor(s.motor))"
        case .cargando: return "Loading the model…"
        case .listo, .trabajando:
            var t = nombreModelo(l.modelo) + " · " + nombreMotor(l.motor ?? s.motor)
            if let e = l.esfuerzo { t += e == "off" ? " · no reasoning" : " · \(e)" }
            return t
        }
    }

    var colorMemoria: Color {
        if l.estado == .parado { return l.memoria >= 70 ? Tema.verde : Tema.ambar }
        return l.memoria >= 10 ? Tema.verde : (l.memoria >= 5 ? Tema.ambar : Tema.rojo)
    }
    var colorSwap: Color { l.swap < 1 ? Tema.verde : (l.swap < 3 ? Tema.ambar : Tema.rojo) }

    func punto(_ real: Bool?) -> Color { l.enMarcha ? ((real ?? false) ? Tema.verde : Tema.rojo) : Tema.gris }

    var notaVision: String {
        guard l.enMarcha, l.vision == true else { return "Reads screenshots and images" }
        if l.motor == .splash { return "About 5 s per image" }
        return (l.visionGPU ?? false) ? "On the GPU: about 8 s per image" : "On the CPU: about 20 s per image"
    }

    var notaContexto: String {
        guard s.motor == .splash else { return CONTEXTOS.first { $0.valor == s.ctxElegido }?.nota ?? "" }
        switch s.ctxElegido {
        case "65536": return "The size benchmarked on 9 Dec"
        case "131072": return "Same memory as 64K; starts fine, not benchmarked"
        case "196608", "262144": return "Tested 20 Dec: cache reuse stays fast"
        default: return "Not tested with Splash"
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            // Cabecera
            HStack(spacing: 11) {
                Image(systemName: "brain.head.profile").font(.system(size: 19, weight: .medium)).foregroundStyle(.white)
                    .frame(width: 40, height: 40)
                    .background(RoundedRectangle(cornerRadius: 11, style: .continuous)
                        .fill(LinearGradient(colors: [Tema.acento, Color(red: 0.30, green: 0.62, blue: 1.0)],
                                             startPoint: .topLeading, endPoint: .bottomTrailing)))
                VStack(alignment: .leading, spacing: 2) {
                    Text("Qwen4").font(.system(size: 16, weight: .bold)).foregroundStyle(.white)
                    Text(subtitulo).font(.system(size: 11)).foregroundStyle(Tema.tenue).lineLimit(1)
                }
                Spacer(minLength: 6)
                HStack(spacing: 5) {
                    Punto(color: colorEstado(l.estado), late: l.estado == .cargando || l.estado == .trabajando)
                    Text(nombreEstado(l.estado)).font(.system(size: 11, weight: .semibold)).foregroundStyle(colorEstado(l.estado)).lineLimit(1)
                }
                .fixedSize()
                .padding(.leading, 6).padding(.trailing, 10).padding(.vertical, 5)
                .background(Capsule().fill(colorEstado(l.estado).opacity(0.13)))
                .overlay(Capsule().stroke(colorEstado(l.estado).opacity(0.3), lineWidth: 1))
            }

            // Datos
            HStack(spacing: 8) {
                Dato(icono: "text.alignleft", titulo: "Context", valor: l.enMarcha ? (l.ctx.map(contextoCorto) ?? "–") : "–")
                Dato(icono: "memorychip", titulo: "Free", valor: "\(l.memoria)%", color: colorMemoria, fraccion: Double(l.memoria) / 100)
                Dato(icono: "arrow.left.arrow.right", titulo: "Swap", valor: "\(decimal(l.swap)) GB", color: colorSwap, fraccion: l.swap / 4)
            }

            if l.estado == .parado && l.memoria < 70 {
                Aviso(icono: "exclamationmark.triangle.fill", texto: "Qwen4 needs about 70% of memory free. Close some apps or use “Free up & start”.", color: Tema.ambar)
            }

            // Opciones
            VStack(alignment: .leading, spacing: 7) {
                Etiqueta(icono: "shippingbox", texto: "Model")
                Segmentos(opciones: modelosDisponibles(), elegido: $s.modeloElegido, activo: l.estado != .parado ? l.modelo : nil)
                Text(s.motor == .llamacpp ? "llama.cpp always runs Ora 3.5bpw" : (MODELOS.first { $0.valor == s.modeloElegido }?.nota ?? "")).font(.system(size: 10.5)).foregroundStyle(Tema.muyTenue).lineLimit(1)
            }
            VStack(alignment: .leading, spacing: 7) {
                Etiqueta(icono: "cpu", texto: "Engine")
                Segmentos(opciones: MOTORES, elegido: $s.motorElegido, activo: l.estado != .parado ? l.motor?.rawValue : nil)
                Text(MOTORES.first { $0.valor == s.motorElegido }?.nota ?? "").font(.system(size: 10.5)).foregroundStyle(Tema.muyTenue).lineLimit(1)
            }
            VStack(alignment: .leading, spacing: 7) {
                Etiqueta(icono: "square.stack.3d.up", texto: "Context")
                Segmentos(opciones: CONTEXTOS, elegido: $s.ctxElegido, activo: l.enMarcha ? l.ctx.map { String($0) } : nil)
                Text(notaContexto).font(.system(size: 10.5)).foregroundStyle(Tema.muyTenue).lineLimit(1)
            }
            VStack(alignment: .leading, spacing: 7) {
                Etiqueta(icono: "sparkles", texto: "Reasoning")
                Segmentos(opciones: ESFUERZOS, elegido: $s.esfuerzoElegido, activo: l.enMarcha ? l.esfuerzo : nil)
                Text(ESFUERZOS.first { $0.valor == s.esfuerzoElegido }?.nota ?? "").font(.system(size: 10.5)).foregroundStyle(Tema.muyTenue).lineLimit(1)
            }
            Tarjeta {
                VStack(spacing: 0) {
                    Fila(icono: "eye", titulo: "Vision", nota: notaVision, punto: punto(l.vision), activo: $s.visionElegida)
                    Rectangle().fill(Tema.borde).frame(height: 1).padding(.leading, 48)
                    if s.motor == .splash {
                        Fila(icono: "bolt", titulo: "DFlash2 speculative decoding", nota: "Always on with Splash", punto: punto(l.motor == .splash ? l.spec : nil), activo: .constant(true)).allowsHitTesting(false)
                    } else {
                        Fila(icono: "bolt", titulo: "MTP speculative decoding", nota: "Generates about 15% faster", punto: punto(l.motor == .llamacpp ? l.spec : nil), activo: $s.specElegida)
                    }
                }
            }

            if s.difiere {
                Aviso(icono: "arrow.triangle.2.circlepath", texto: (l.motor ?? s.motor) != s.motor ? "\(l.motor?.nombre ?? "") is running. Restart to switch to \(s.motor.nombre): only one engine fits in memory." : "You changed some options. Restart to apply them: the green dot marks what the server is using.", color: Tema.acento)
            }
            if let a = s.aviso { Aviso(icono: "info.circle.fill", texto: a, color: Tema.ambar) }

            // Acciones
            HStack(spacing: 8) {
                switch l.estado {
                case .parado:
                    BotonGrande(icono: "play.fill", titulo: s.ocupado ?? "Start", color: Tema.verde, desactivado: s.ocupado != nil) { s.hacer("Starting…") { await s.arrancar() } }
                    BotonGrande(icono: "wand.and.stars", titulo: "Free up & start", color: .white, relleno: false, desactivado: s.ocupado != nil) { s.hacer("Freeing up…") { await s.despejarYArrancar() } }
                case .cargando:
                    BotonGrande(icono: "stop.fill", titulo: s.ocupado ?? "Stop", color: Tema.rojo, relleno: false, desactivado: s.ocupado != nil) { s.hacer("Stopping…") { await s.parar() } }
                case .listo, .trabajando:
                    BotonGrande(icono: "arrow.clockwise", titulo: s.ocupado ?? "Restart", color: s.difiere ? Tema.acento : .white, relleno: s.difiere, tinta: .white, desactivado: s.ocupado != nil) { s.hacer("Restarting…") { await s.reiniciar() } }
                    BotonGrande(icono: "stop.fill", titulo: "Stop", color: Tema.rojo, relleno: false, desactivado: s.ocupado != nil) { s.hacer("Stopping…") { await s.pararConAviso() } }
                }
            }

            // Pie
            Rectangle().fill(Tema.borde).frame(height: 1)
            HStack(spacing: 2) {
                BotonPie(icono: "arrow.triangle.2.circlepath", titulo: "Clients", desactivado: !l.enMarcha) { s.hacer("Syncing…") { await s.ajustarContexto() } }
                    .help("Sync the context of pi, OpenCode, Freehand, DeepSeek Harness and Codex to the server’s")
                BotonPie(icono: "trash", titulo: s.tamCache ?? "Cache", desactivado: l.estado != .parado || s.ocupado != nil || s.tamCache == "Empty") { s.hacer("Clearing…") { await s.borrarCache() } }
                    .help(l.estado != .parado ? "Splash's prefix cache: \(s.tamCache ?? "?"). Stop the server to clear it" : "Clear Splash's prefix cache (\(s.tamCache ?? "?")); the next long conversation re-reads once")
                BotonPie(icono: "doc.text.magnifyingglass", titulo: "Log") { NSWorkspace.shared.open(URL(fileURLWithPath: (l.motor ?? s.motor).registro)) }
                    .help("Open the server log")
                BotonPie(icono: "book", titulo: "Guide") { NSWorkspace.shared.open(URL(fileURLWithPath: RAIZ + "/LEEME.md")) }
                    .help("Open the guide (LEEME.md)")
                BotonPie(icono: s.alIniciar ? "checkmark.circle.fill" : "sunrise", titulo: "At login", marcado: s.alIniciar) { s.cambiarAlIniciar(!s.alIniciar) }
                    .help("Open this app at login")
                BotonPie(icono: "xmark.circle", titulo: "Quit") { NSApp.terminate(nil) }
                    .help("Quit the app; the server keeps running")
            }
            .padding(.top, -6).padding(.bottom, -6)
        }
        .padding(16)
        .frame(width: 348)
        .background(LinearGradient(colors: [Color(red: 0.12, green: 0.125, blue: 0.16), Tema.fondo], startPoint: .top, endPoint: .bottom))
        .environment(\.colorScheme, .dark)
    }
}

// Punto de color para la barra de menús (no es plantilla, para que conserve el color).
func puntoBarra(_ e: Estado) -> NSImage {
    let c: NSColor
    switch e {
    case .parado: c = NSColor(red: 1.0, green: 0.27, blue: 0.27, alpha: 1)
    case .cargando: c = NSColor(red: 1.0, green: 0.70, blue: 0.15, alpha: 1)
    case .listo, .trabajando: c = NSColor(red: 0.16, green: 0.80, blue: 0.42, alpha: 1)
    }
    let img = NSImage(size: NSSize(width: 12, height: 16), flipped: false) { _ in
        c.setFill()
        NSBezierPath(ovalIn: NSRect(x: 1.5, y: 3.5, width: 9, height: 9)).fill()
        if e == .trabajando {
            NSColor.white.withAlphaComponent(0.9).setFill()
            NSBezierPath(ovalIn: NSRect(x: 4.5, y: 6.5, width: 3, height: 3)).fill()
        }
        return true
    }
    img.isTemplate = false
    return img
}

@main
struct Qwen4App: App {
    @StateObject private var s = Servidor()

    init() {
        let args = CommandLine.arguments
        // Modo de prueba sin interfaz: «Qwen4 --estado» imprime lo que vería el menú y sale.
        if args.contains("--estado") {
            let sem = DispatchSemaphore(value: 0)
            Task.detached {
                let l = await leer(arrancandoDesde: nil)
                print("motor=\(l.motor?.rawValue ?? "-") modelo=\(l.modelo ?? "-") estado=\(l.estado) ctx=\(l.ctx.map { String($0) } ?? "-") esfuerzo=\(l.esfuerzo ?? "-") vision=\(l.vision.map { String($0) } ?? "-") spec=\(l.spec.map { String($0) } ?? "-") memoria_libre=\(l.memoria)% swap=\(String(format: "%.2f", l.swap))GB")
                sem.signal()
            }
            sem.wait(); exit(0)
        }
        // «Qwen4 --accion parar» o «Qwen4 --accion arrancar "CTX=65536 ESFUERZO=high"» ejecutan lo mismo que los botones.
        if let i = args.firstIndex(of: "--accion"), args.count > i + 1 {
            // Tercer argumento opcional: llamacpp (por defecto) o splash.
            let m = Motor(rawValue: args.count > i + 3 ? args[i + 3] : (args.count > i + 2 && args[i + 1] == "parar" ? args[i + 2] : "llamacpp")) ?? .llamacpp
            let orden = args[i + 1] == "parar" ? ordenParar(m) : ordenArrancar(args.count > i + 2 ? args[i + 2] : "CTX=65536 ESFUERZO=high", m)
            let sem = DispatchSemaphore(value: 0)
            Task.detached {
                let t0 = Date()
                let (cod, salida) = await ejecutar(orden)
                print("código \(cod) en \(String(format: "%.1f", Date().timeIntervalSince(t0))) s: \(salida.trimmingCharacters(in: .whitespacesAndNewlines))")
                sem.signal()
            }
            sem.wait(); exit(0)
        }
        // «Qwen4 --captura salida.png [estado]» dibuja el panel con datos de ejemplo en un PNG y sale.
        if let i = args.firstIndex(of: "--captura"), args.count > i + 1 {
            let e = Estado(rawValue: args.count > i + 2 ? args[i + 2] : "listo") ?? .listo
            let mc = Motor(rawValue: args.count > i + 3 ? args[i + 3] : "llamacpp") ?? .llamacpp
            var l = Lectura(); l.estado = e
            if e != .parado { l.motor = mc; l.modelo = "ora" }
            l.memoria = e == .parado ? 62 : 11; l.swap = e == .parado ? 0.4 : 1.6
            if e != .parado { l.ctx = 65536; l.esfuerzo = "high"; l.vision = true; l.visionGPU = true; l.spec = true; l.quant = "IQ3_XXS" }
            let sim = Servidor(simulada: l)
            sim.motorElegido = mc.rawValue; sim.modeloElegido = "ora"
            sim.ctxElegido = e == .trabajando ? "131072" : "65536"; sim.esfuerzoElegido = "high"
            sim.visionElegida = true; sim.specElegida = true
            let r = ImageRenderer(content: Panel(s: sim))
            r.scale = 2
            if let img = r.nsImage, let tiff = img.tiffRepresentation, let rep = NSBitmapImageRep(data: tiff),
               let png = rep.representation(using: .png, properties: [:]) {
                try? png.write(to: URL(fileURLWithPath: args[i + 1])); print("captura en \(args[i + 1])")
            } else { print("no se pudo dibujar") }
            exit(0)
        }
    }

    var etiqueta: String {
        switch s.lectura.estado {
        case .parado: return "Q4"
        case .cargando: return "Q4 …"
        case .listo, .trabajando:
            var t = s.lectura.ctx.map(contextoCorto) ?? "Q4"
            if s.lectura.esfuerzo == "off" { t += " off" }
            return t
        }
    }

    var body: some Scene {
        MenuBarExtra {
            Panel(s: s)
        } label: {
            Image(nsImage: puntoBarra(s.lectura.estado))
            Text(etiqueta)
        }
        .menuBarExtraStyle(.window)
    }
}
