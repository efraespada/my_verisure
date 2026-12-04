import { html } from "lit";
import { styleMap } from "lit/directives/style-map.js";

const messages = {
  en: { title: "Reported detections", kinds: { person: "Person", pet: "Animal", bus: "Bus", bicycle: "Bicycle",
    car: "Car", machinery: "Machinery", motorcycle: "Motorcycle", truck: "Truck", unknown: "Unknown detection" } },
  es: { title: "Detecciones informadas", kinds: { person: "Persona", pet: "Animal", bus: "Autobús", bicycle: "Bicicleta",
    car: "Coche", machinery: "Maquinaria", motorcycle: "Motocicleta", truck: "Camión", unknown: "Detección desconocida" } },
};

export function historicalPhotoView(source, boxes, description, language) {
  const { title, kinds } = language?.startsWith("es") ? messages.es : messages.en;
  return html`<div>
    <div class="activity-still">
      <img src=${source} alt=${description} decoding="async">
      ${boxes.map(box => html`<span aria-hidden="true" class="activity-detection-box"
        style=${styleMap({ left: `${box.left}%`, top: `${box.top}%`, width: `${box.width}%`, height: `${box.height}%` })}>
        <span>${kinds[box.kind]}</span>
      </span>`)}
    </div>
    ${boxes.length ? html`<ul aria-label=${title}>${boxes.map(box => html`<li>${kinds[box.kind]}</li>`)}</ul>` : ""}
  </div>`;
}
