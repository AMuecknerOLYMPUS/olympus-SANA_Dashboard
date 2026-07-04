import TestInput from "../assets/test_input_1.json"

export const fetchData = async () => {
  let baseUrl = window.location.protocol + "//" + window.location.host;
    // Holt Basis-URL der aktuellen Seite OHNE Port.
    // window.location.origin funktioniert nur, falls zufällig kein Port angegeben wurde.
    // Wenn der Frontend-HTTP(S)-Server und die REST-API über den gleichen Port
    // laufen (mit Hilfe von nginx) kann man wieder window.location.origin
    // verwenden. Dann aber in der folgenden Zeile ohne den Port :5001

  if (window.location.port==3000) {
    console.log("Detected development build using port 3000");

    // to read input json from file:
    //return TestInput;

    baseUrl = window.location.protocol + "//" + window.location.hostname + ":5001";
  }

  const response = await fetch(`${baseUrl}/sana/dashboard`).catch(
    (error) => {
      console.log(error);
    }
  );

  if (response) {
    const data = await response.json();
    //console.log(data)
    return data;
  } else {
    return {};
  }
};
