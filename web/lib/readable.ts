/** Show a feature name with spaces: "StakeholderViewpoint" becomes "Stakeholder Viewpoint". */
export function readable(name: string): string {
    return name.replace(/([a-z])([A-Z])/g, "$1 $2").replace(/([A-Z])([A-Z][a-z])/g, "$1 $2");
}
