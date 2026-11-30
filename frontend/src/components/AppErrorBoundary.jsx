import { Component } from "react";

export class AppErrorBoundary extends Component {
  state = { hasError: false };

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(error, errorInfo) {
    console.error("Error inesperado en ECG Research Monitor", error, errorInfo);
  }

  render() {
    if (!this.state.hasError) {
      return this.props.children;
    }

    return (
      <main className="fatal-error-page" role="alert" aria-live="assertive">
        <span className="section-eyebrow">Error inesperado</span>
        <h1>El visor no ha podido continuar</h1>
        <p>
          Recarga la aplicación. Si el problema se repite, conserva el mensaje de
          la consola y revisa la fuente de datos utilizada.
        </p>
        <p className="fatal-error-caveat">
          Prototipo académico sin finalidad diagnóstica. No utilices esta
          interfaz para tomar decisiones clínicas.
        </p>
        <button type="button" onClick={() => window.location.reload()}>
          Recargar aplicación
        </button>
      </main>
    );
  }
}
