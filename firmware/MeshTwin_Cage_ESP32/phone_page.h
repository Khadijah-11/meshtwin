// Copy of dashboard/phone/phone.html, served on the MeshTwin Wi-Fi
#pragma once
#include <pgmspace.h>
static const char PHONE_HTML[] PROGMEM = R"PHONE(<!doctype html>
<html lang="fr">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width,initial-scale=1" />
    <title>MeshTwin en direct</title>
    <style>
      body {
        margin: 0;
        background: #06131f;
        color: #dcecf7;
        font:
          16px/1.4 system-ui,
          sans-serif;
      }
      main {
        max-width: 520px;
        margin: auto;
        padding: 14px;
      }
      h1 {
        font-size: 19px;
        margin: 4px 0 2px;
      }
      .sub {
        font-size: 12px;
        color: #8fb0c6;
        margin-bottom: 12px;
      }
      #card {
        border-radius: 14px;
        padding: 18px;
        text-align: center;
        background: #064e3b;
        border: 2px solid #22c55e;
      }
      #st {
        font-size: 30px;
        font-weight: 800;
      }
      #ds {
        font-size: 14px;
        margin-top: 4px;
      }
      .g {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 8px;
        margin-top: 12px;
      }
      .t {
        background: #0c2233;
        border: 1px solid #1e4560;
        border-radius: 10px;
        padding: 9px;
      }
      .t b {
        display: block;
        font-size: 20px;
      }
      .t span {
        font-size: 12px;
        color: #8fb0c6;
      }
      #tl {
        display: flex;
        height: 16px;
        border-radius: 5px;
        overflow: hidden;
        margin-top: 12px;
        border: 1px solid #1e4560;
      }
      #tl i {
        flex: 1;
      }
      .f {
        font-size: 12px;
        color: #8fb0c6;
        margin-top: 10px;
      }
    </style>
  </head>
  <body>
    <main>
      <h1>MeshTwin Cage · en direct</h1>
      <div class="sub">Jumeau numérique de la cage · IA sur l’ESP32</div>
      <div id="card">
        <div id="st">En attente…</div>
        <div id="ds">En attente du premier échantillon envoyé par le PC</div>
      </div>
      <div class="g">
        <div class="t"><span>Courant extérieur</span><b id="vo">–</b></div>
        <div class="t"><span>Courant intérieur</span><b id="vi">–</b></div>
        <div class="t"><span>Colmatage (perte de débit)</span><b id="ls">–</b></div>
        <div class="t"><span>O₂ intérieur</span><b id="ox">–</b></div>
        <div class="t"><span>Température</span><b id="te">–</b></div>
        <div class="t"><span>pH · salinité</span><b id="ph">–</b></div>
        <div class="t"><span>Temps IA sur la puce</span><b id="us">–</b></div>
        <div class="t"><span>Échantillons analysés</span><b id="n">–</b></div>
      </div>
      <div class="f">Derniers états (le plus récent à droite)</div>
      <div id="tl"></div>
      <div class="f" id="ft">Connexion…</div>
    </main>
    <script>
      {
        const D = {
          NORMAL: ['Renouvellement de l’eau et oxygène corrects', 'ok'],
          FOULING_WARN: ['Le filet se colmate : prévoir un nettoyage', 'w'],
          FOULING_CRIT: ['Filet fortement colmaté : nettoyer maintenant', 'c'],
          LOW_DO: ['O₂ sous 70 % de saturation : réduire le nourrissage', 'w'],
          HYPOXIA: ['O₂ sous 45 % : arrêter le nourrissage, aérer', 'c'],
          STRONG_CURRENT: ['Courant fort : filet et poissons à risque', 'c'],
          THERMAL_STRESS: ['Température hors de la zone de confort', 'w'],
          SENSOR_FAULT: ['Un capteur donne des valeurs impossibles', 'f'],
        };
        const FR = {
          NORMAL: 'NORMAL',
          FOULING_WARN: 'COLMATAGE – ALERTE',
          FOULING_CRIT: 'COLMATAGE CRITIQUE',
          LOW_DO: 'O₂ BAS',
          HYPOXIA: 'HYPOXIE',
          STRONG_CURRENT: 'COURANT FORT',
          THERMAL_STRESS: 'STRESS THERMIQUE',
          SENSOR_FAULT: 'CAPTEUR DÉFAILLANT',
        };
        const C = {
          ok: ['#064e3b', '#22c55e'],
          w: ['#713f12', '#f59e0b'],
          c: ['#7f1d1d', '#ef4444'],
          f: ['#4c1d95', '#a855f7'],
        };
        const N = [
          'NORMAL',
          'FOULING_WARN',
          'FOULING_CRIT',
          'LOW_DO',
          'HYPOXIA',
          'STRONG_CURRENT',
          'THERMAL_STRESS',
          'SENSOR_FAULT',
        ];
        const $ = (i) => document.getElementById(i);
        async function poll() {
          try {
            const r = await fetch('/data', { cache: 'no-store' });
            const d = await r.json();
            if (d.n > 0) {
              const s = d.state,
                k = (D[s] || ['', 'ok'])[1];
              $('st').textContent = FR[s] || s;
              $('ds').textContent = D[s] ? D[s][0] : '';
              $('card').style.background = C[k][0];
              $('card').style.borderColor = C[k][1];
              $('vo').textContent = d.v_out.toFixed(2) + ' m/s';
              $('vi').textContent = d.v_in.toFixed(2) + ' m/s';
              $('ls').textContent = (100 * d.loss).toFixed(0) + ' %';
              $('ox').textContent = d.do.toFixed(1) + ' mg/L · ' + d.sat.toFixed(0) + ' %';
              $('te').textContent = d.temp.toFixed(1) + ' °C';
              $('ph').textContent = d.ph.toFixed(2) + ' · ' + d.sal.toFixed(1);
              $('us').textContent = d.us + ' µs';
              $('n').textContent = d.n;
              $('tl').innerHTML = (d.hist || [])
                .map((c) => `<i style="background:${C[(D[N[c]] || ['', 'ok'])[1]][1]}"></i>`)
                .join('');
            }
            $('ft').textContent =
              (d.src || 'ESP32') +
              (d.age_ms > 3000
                ? ' · aucun nouvel échantillon depuis ' + Math.round(d.age_ms / 1000) + ' s'
                : ' · en direct') +
              ' · actualisation 1 s';
          } catch (e) {
            $('ft').textContent = 'Connexion perdue, nouvel essai…';
          }
          setTimeout(poll, 1000);
        }
        poll();
      }
    </script>
  </body>
</html>
)PHONE";
