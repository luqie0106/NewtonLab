export interface Parameters {
  wavelength: number; curvature: number; index: number; gap: number; extent: number;
  visibility: number; geometry: 'paraxial' | 'spherical'; mode: 'mono' | 'white';
}
export interface Simulation {
  parameters: Parameters; image: string; imageLayout: 'quadrant'; radius: number[];
  intensity: number[]; thickness: number[]; centerIntensity: number; pixelPitch: number;
  rings: {order: number; dark: number | null; bright: number | null}[];
}
export interface Reading {
  order: number; left: number; right: number; diameter: number; diameterSquared: number;
  sampledRadius: number; noiseUm: number; source: string; parameters: Parameters;
}
export interface Fit {
  target: 'curvature' | 'wavelength'; value: number; reference: number; relativeError: number;
  slope: number; intercept: number; rSquared: number; standardError: number; rmse: number; residuals: number[];
}
export interface Point { radius: number; thickness: number; opd: number; phase: number }
export interface Validation {name: string; passed: boolean; detail: string}
export interface Bridge {
  simulate(p: Parameters): Promise<Simulation>;
  inspect_point(p: Parameters, radius: number): Promise<Point>;
  measure(p: Parameters, radius: number, order: number, noise: number): Promise<Reading>;
  auto_measure(p: Parameters, noise: number): Promise<Reading[]>;
  fit(p: Parameters, rows: Reading[], target: string): Promise<Fit>;
  validate(): Promise<Validation[]>;
  export_file(name: string, content: string): Promise<boolean>;
}
declare global { interface Window { pywebview?: { api: Bridge } } }
