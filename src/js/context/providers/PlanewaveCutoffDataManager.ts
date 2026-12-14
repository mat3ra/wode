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
 * The highest cutoffs suggested across the pseudopotentials of all elements, so that every
 * element is converged; 0 for an expansion no pseudopotential suggests a cutoff for.
 */
export function getHighestSuggestedCutoffs(pseudopotentials: MethodDataPseudopotential[] = []) {
    return pseudopotentials.reduce(
        (highest, pseudopotential) => ({
            wavefunction: Math.max(
                highest.wavefunction,
                getSuggestedCutoff(pseudopotential, "wavefunction"),
            ),
            density: Math.max(highest.density, getSuggestedDensityCutoff(pseudopotential)),
        }),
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
     * Cutoffs suggested by the pseudopotentials when they suggest any, otherwise the defaults of
     * the application.
     */
    getDefaultData(): Cutoffs {
        const applicationDefaults = this.getApplicationDefaultData();
        const suggested = getHighestSuggestedCutoffs(this.methodData?.pseudo);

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
