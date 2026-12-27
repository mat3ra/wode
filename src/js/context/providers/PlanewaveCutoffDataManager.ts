import JSONSchemasInterface from "@mat3ra/esse/dist/js/esse/JSONSchemasInterface";
import type { CutoffsContextItemSchema } from "@mat3ra/esse/dist/js/types";
import type { JSONSchema7 } from "json-schema";

import applicationContextMixin, {
    type ApplicationContextMixin,
    type ApplicationExternalContext,
} from "../mixins/ApplicationContextMixin";
import ContextProvider, {
    type BaseExternalContext,
    type UnitContext,
} from "./base/ContextProvider";
import type {
    MethodDataExternalContext,
    MethodDataPseudopotential,
} from "./by_application/espresso/QEPWXInputDataManager";

type ApplicationName = "vasp" | "espresso" | "q3";

type Schema = CutoffsContextItemSchema;
type PlanewaveExternalContext = BaseExternalContext &
    ApplicationExternalContext &
    MethodDataExternalContext;

type CutoffEntity = "wavefunction" | "density";
type AccuracyLevel = "standard" | "high" | "low";
type Cutoffs = { wavefunction?: number; density?: number };

// eslint-disable-next-line @typescript-eslint/no-empty-interface
interface PlanewaveCutoffDataManager extends ApplicationContextMixin {}

// Type guard to check if a string is a valid ApplicationName
function isApplicationName(name: string): name is ApplicationName {
    return name === "vasp" || name === "espresso" || name === "q3";
}

// TODO: create a task to move this handling to standata
const cutoffConfig: Record<ApplicationName, { wavefunction?: number; density?: number }> = {
    vasp: { wavefunction: undefined, density: undefined },
    espresso: { wavefunction: 40, density: 200 },
    q3: { wavefunction: 30, density: 240 },
};

const defaultData = {
    wavefunction: undefined,
    density: undefined,
};

/**
 * Density cutoff as a multiple of the wavefunction cutoff, used when a pseudopotential suggests
 * no density cutoff: ultrasoft pseudopotentials need a harder augmentation charge.
 */
const ULTRASOFT_DENSITY_TO_WAVEFUNCTION_RATIO = 8;
const DEFAULT_DENSITY_TO_WAVEFUNCTION_RATIO = 4;

/**
 * Cutoff a pseudopotential suggests for one plane-wave expansion at an accuracy level, in Ry;
 * 0 when it suggests none.
 */
function getSuggestedCutoff(
    pseudopotential: MethodDataPseudopotential,
    cutoffEntity: CutoffEntity,
    accuracyLevel: AccuracyLevel = "standard",
): number {
    const cutoffs = pseudopotential.cutoffs?.[cutoffEntity] || [];
    return cutoffs.find((cutoff) => cutoff.accuracy_level === accuracyLevel)?.value ?? 0;
}

/**
 * Suggested density cutoff of a pseudopotential, derived from its wavefunction cutoff when the
 * pseudopotential suggests no density cutoff.
 */
function getSuggestedDensityCutoff(pseudopotential: MethodDataPseudopotential): number {
    const densityCutoff = getSuggestedCutoff(pseudopotential, "density");
    if (densityCutoff > 0) {
        return densityCutoff;
    }
    const ratio =
        pseudopotential.type === "us"
            ? ULTRASOFT_DENSITY_TO_WAVEFUNCTION_RATIO
            : DEFAULT_DENSITY_TO_WAVEFUNCTION_RATIO;
    return getSuggestedCutoff(pseudopotential, "wavefunction") * ratio;
}

/**
 * Cutoffs one element needs: those its pseudopotential suggests, or the fallback (the
 * application defaults) when it suggests none; 0 for an expansion the fallback leaves unset.
 */
function getElementCutoffs(
    pseudopotential: MethodDataPseudopotential,
    fallbackCutoffs: Cutoffs,
): Required<Cutoffs> {
    const wavefunction = getSuggestedCutoff(pseudopotential, "wavefunction");
    if (wavefunction > 0) {
        return { wavefunction, density: getSuggestedDensityCutoff(pseudopotential) };
    }
    return {
        wavefunction: fallbackCutoffs.wavefunction ?? 0,
        density: fallbackCutoffs.density ?? 0,
    };
}

/**
 * The highest cutoffs any element needs, so that every element is converged. An element whose
 * pseudopotential suggests no cutoffs counts with the fallback cutoffs, so these win whenever
 * they exceed the suggestions of the other elements.
 */
export function getHighestSuggestedCutoffs(
    pseudopotentials: MethodDataPseudopotential[] = [],
    fallbackCutoffs: Cutoffs = {},
): Required<Cutoffs> {
    return pseudopotentials.reduce(
        (highest, pseudopotential) => {
            const elementCutoffs = getElementCutoffs(pseudopotential, fallbackCutoffs);
            return {
                wavefunction: Math.max(highest.wavefunction, elementCutoffs.wavefunction),
                density: Math.max(highest.density, elementCutoffs.density),
            };
        },
        { wavefunction: 0, density: 0 },
    );
}

const jsonSchemaId = "context-providers-directory/planewave-cutoffs-context-provider";

class PlanewaveCutoffDataManager extends ContextProvider<Schema, PlanewaveExternalContext> {
    readonly name = "cutoffs" as const;

    readonly domain = "important" as const;

    readonly entityName = "subworkflow" as const;

    readonly jsonSchema: JSONSchema7;

    readonly uiSchema = {
        wavefunction: {},
        density: {},
    } as const;

    readonly extraData = {};

    readonly methodData: PlanewaveExternalContext["methodData"];

    static createFromUnitContext(
        unitContext: UnitContext,
        externalContext: PlanewaveExternalContext,
    ) {
        const contextItem = this.findContextItem<Schema>(unitContext, "cutoffs");

        return new PlanewaveCutoffDataManager(contextItem, externalContext);
    }

    constructor(contextItem: Partial<Schema>, externalContext: PlanewaveExternalContext) {
        super(contextItem, externalContext);
        this.initApplicationContextMixin(externalContext);
        this.methodData = externalContext.methodData;

        const { wavefunction, density } = this.getDefaultData();

        const jsonSchema = JSONSchemasInterface.getPatchedSchemaById(jsonSchemaId, {
            wavefunction: { default: wavefunction },
            density: { default: density },
        });

        if (!jsonSchema) {
            throw new Error("Failed to get patched JSON schema");
        }

        this.jsonSchema = jsonSchema;
    }

    /**
     * The highest cutoffs needed by the elements, each counting with its pseudopotential's
     * suggestions or with the application defaults when it has none; the application defaults
     * when there are no pseudopotentials.
     */
    getDefaultData(): Cutoffs {
        const applicationDefaults = this.getApplicationDefaultData();
        const suggested = getHighestSuggestedCutoffs(this.methodData?.pseudo, applicationDefaults);

        return {
            wavefunction:
                suggested.wavefunction > 0
                    ? suggested.wavefunction
                    : applicationDefaults.wavefunction,
            density: suggested.density > 0 ? suggested.density : applicationDefaults.density,
        };
    }

    private getApplicationDefaultData(): Cutoffs {
        const applicationName = this.application.name;

        // Type-safe check: ensure application name is valid and exists in config
        if (!isApplicationName(applicationName)) {
            // Fallback to default values if application is not supported
            return defaultData;
        }

        const config = cutoffConfig[applicationName];

        if (!config) {
            // Fallback to default values if application is not in cutoffConfig
            return defaultData;
        }

        const { wavefunction, density } = config;

        return {
            wavefunction: wavefunction ?? defaultData.wavefunction,
            density: density ?? defaultData.density,
        };
    }
}

applicationContextMixin(PlanewaveCutoffDataManager.prototype);

export default PlanewaveCutoffDataManager;
