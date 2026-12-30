import JSONSchemasInterface from "@mat3ra/esse/dist/js/esse/JSONSchemasInterface";
import esseSchemas from "@mat3ra/esse/dist/js/schemas.json";
import type { ApplicationSchema, FileDataItem } from "@mat3ra/esse/dist/js/types";
import { expect } from "chai";
import type { JSONSchema7 } from "json-schema";

import type { MethodDataPseudopotential } from "../../src/js/context/providers/by_application/espresso/QEPWXInputDataManager";
import PlanewaveCutoffDataManager, {
    getHighestSuggestedCutoffs,
} from "../../src/js/context/providers/PlanewaveCutoffDataManager";

const espresso = { name: "espresso" } as ApplicationSchema;

/** Method data item with the stored fields the suggested cutoffs are read from. */
type PseudopotentialItem = MethodDataPseudopotential &
    Partial<Pick<FileDataItem, "type" | "cutoffs">>;

/**
 * Pseudopotential with suggested cutoffs at the standard accuracy level, as the pseudos tree
 * metadata stores them (values in Ry).
 */
function createPseudopotential(
    element: MethodDataPseudopotential["element"],
    type: PseudopotentialItem["type"],
    wavefunction?: number,
    density?: number,
): PseudopotentialItem {
    const toLevels = (value?: number) =>
        value === undefined
            ? undefined
            : [{ accuracy_level: "standard" as const, value, unit: "Ry" as const }];
    return {
        element,
        type,
        cutoffs: { wavefunction: toLevels(wavefunction), density: toLevels(density) },
    };
}

function createProvider(pseudo: PseudopotentialItem[]) {
    return new PlanewaveCutoffDataManager({}, { application: espresso, methodData: { pseudo } });
}

describe("PlanewaveCutoffDataManager", () => {
    before(() => {
        JSONSchemasInterface.setSchemas(esseSchemas as JSONSchema7[]);
    });

    it("uses the application defaults when the pseudopotentials suggest no cutoffs", () => {
        const provider = createProvider([{ element: "Si" }]);

        expect(provider.getDefaultData()).to.deep.equal({ wavefunction: 40, density: 200 });
    });

    it("uses the highest suggested cutoffs across elements", () => {
        const provider = createProvider([
            createPseudopotential("Si", "nc", 36, 150),
            createPseudopotential("O", "nc", 84, 300),
        ]);

        expect(provider.getDefaultData()).to.deep.equal({ wavefunction: 84, density: 300 });
    });

    it("counts an element without suggested cutoffs with the application defaults", () => {
        const silicon = createPseudopotential("Si", "paw", 20);
        const lanthanum = { element: "La" as const, type: "paw" as const };

        expect(createProvider([silicon, lanthanum]).getDefaultData()).to.deep.equal({
            wavefunction: 40,
            density: 200,
        });
    });

    it("keeps suggested cutoffs above the application defaults", () => {
        const oxygen = createPseudopotential("O", "nc", 84);
        const lanthanum = { element: "La" as const, type: "paw" as const };

        expect(createProvider([oxygen, lanthanum]).getDefaultData()).to.deep.equal({
            wavefunction: 84,
            density: 336,
        });
    });

    it("derives the density cutoff from the wavefunction cutoff when none is suggested", () => {
        expect(getHighestSuggestedCutoffs([createPseudopotential("Si", "nc", 36)])).to.deep.equal({
            wavefunction: 36,
            density: 144,
        });
        expect(getHighestSuggestedCutoffs([createPseudopotential("Si", "us", 36)])).to.deep.equal({
            wavefunction: 36,
            density: 288,
        });
    });

    it("does not depend on the order of the pseudopotentials", () => {
        const ultrasoft = createPseudopotential("Fe", "us", 40);
        const normConserving = createPseudopotential("O", "nc", 60);

        expect(getHighestSuggestedCutoffs([ultrasoft, normConserving])).to.deep.equal(
            getHighestSuggestedCutoffs([normConserving, ultrasoft]),
        );
        expect(getHighestSuggestedCutoffs([normConserving, ultrasoft]).density).to.equal(320);
    });
});
