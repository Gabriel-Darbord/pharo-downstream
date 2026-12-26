"
I write down packages that are in a repository and that nobody loaded, such as a tool for a server that builds the project. I read them and install nothing. So a name that only such a package defines is not known, and I say of each line that it was not loaded.

I leave out what is not for this image: a package with the version of Pharo or another Smalltalk in its name, and one that the baseline names but does not give to this version of Pharo.

```smalltalk
| repository |
repository := IceRepository registry anyOne.
String streamContents: [ :s | (DsSourceCatalogue on: s) writeUnloadedPackagesOf: repository baseline: BaselineOfDownstream ]
```
"
Class {
	#name : 'DsSourceCatalogue',
	#superclass : 'DsCatalogue',
	#instVars : [
		'definitions'
	],
	#category : 'Downstream-Runner',
	#package : 'Downstream-Runner'
}

{ #category : 'private' }
DsSourceCatalogue >> classFor: aString [
	"The class, or the nearest superclass that is loaded."

	| name |
	name := aString.
	[ name isNotNil and: [ (self class environment includesKey: name asSymbol) not and: [ definitions includesKey: name ] ] ]
		whileTrue: [ name := (definitions at: name) superclassName ].
	^ name ifNil: [ Object ] ifNotNil: [ self class environment at: name asSymbol ifAbsent: [ Object ] ]
]

{ #category : 'private' }
DsSourceCatalogue >> isForAnotherImage: aString [

	^ (#( 'BaselineOf' 'ConfigurationOf' ) anySatisfy: [ :each | aString beginsWith: each ]) or: [
			  (#( 'Squeak' 'GemStone' 'VisualWorks' 'VASmalltalk' 'Cuis' 'Dolphin' ) anySatisfy: [ :each |
				   aString includesSubstring: each caseSensitive: false ]) or: [ '.*[Pp]haro[-.]?[0-9].*' asRegex matches: aString ] ]
]

{ #category : 'private' }
DsSourceCatalogue >> namesForOtherVersionsIn: aBaselineClass [
	"The names that the baseline has in its code, without those that it gives to this version of Pharo."

	| given |
	aBaselineClass ifNil: [ ^ #(  ) ].
	given := [ aBaselineClass project version packages collect: [ :each | each name asString ] as: Set ]
		         on: Error
		         do: [ ^ #(  ) ].
	^ aBaselineClass methods flatCollect: [ :each |
			  each allLiterals
				  select: [ :literal | literal isString and: [ (given includes: literal asString) not ] ]
				  thenCollect: [ :literal | literal asString ] ]
]

{ #category : 'private' }
DsSourceCatalogue >> traitsIn: aString [
	"The names in a composition such as `TFoo + (TBar - {#baz})`."

	aString ifNil: [ ^ #(  ) ].
	^ (aString substrings: ' +-@{}>()') select: [ :each | each first isUppercase ]
]

{ #category : 'private' }
DsSourceCatalogue >> unloadedAmong: aCollection baseline: aBaselineClass [

	| loaded others |
	loaded := self class packageOrganizer packages collect: [ :each | each name asString ] as: Set.
	others := self namesForOtherVersionsIn: aBaselineClass.
	^ aCollection reject: [ :each |
			  | name |
			  name := each name asString.
			  (loaded includes: name) or: [ (others includes: name) or: [ self isForAnotherImage: name ] ] ]
]

{ #category : 'private' }
DsSourceCatalogue >> usesOfDefinition: aDefinition slots: aDsSlots [

	| tree class |
	^ [
		  class := self classFor: aDefinition className asString.
		  aDefinition classIsMeta ifTrue: [ class := class classSide ].
		  tree := OCParser parseFaultyMethod: aDefinition source.
		  tree doSemanticAnalysisIn: class.
		  self usesIn: (DsUses ofTree: tree source: aDefinition source slots: aDsSlots) ]
		  on: Error
		  do: [ :ex | { ('usesError' -> ex description asString) } ]
]

{ #category : 'private' }
DsSourceCatalogue >> writeClassDefinition: aDefinition in: aString [
	"JSON has no way to share an array, so each is a new one."

	self writeLine: {
			('kind' -> 'class').
			('name' -> aDefinition className asString).
			('package' -> aString).
			('superclass' -> (aDefinition superclassName ifNotNil: [ :name | name asString ])).
			('isTrait' -> aDefinition isTraitDefinition).
			('slots' -> (self namesOf: aDefinition instVarNames)).
			('classSlots' -> (self namesOf: aDefinition classInstVarNames)).
			('classVariables' -> (self namesOf: aDefinition classVarNames)).
			('pools' -> (self namesOf: aDefinition poolDictionaries)).
			('traits' -> (self namesOf: (self traitsIn: aDefinition traitCompositionString))).
			('fromTraits' -> Array new).
			('classFromTraits' -> Array new).
			('unloaded' -> true) }
]

{ #category : 'private' }
DsSourceCatalogue >> writeMethodDefinition: aDefinition in: aString slots: aDsSlots [

	| owner |
	owner := aDefinition className asString.
	self writeLine: {
			('kind' -> 'method').
			('class' -> (aDefinition classIsMeta
				  ifTrue: [ owner , ' class' ]
				  ifFalse: [ owner ])).
			('selector' -> aDefinition selector asString).
			('package' -> aString).
			('protocol' -> aDefinition category asString).
			('source' -> aDefinition source withUnixLineEndings).
			('unloaded' -> true) } , (self usesOfDefinition: aDefinition slots: aDsSlots)
]

{ #category : 'private' }
DsSourceCatalogue >> writeSnapshot: aSnapshot named: aString [

	| slots |
	slots := DsSlots new.
	definitions := Dictionary new.
	aSnapshot definitions do: [ :each | each isClassDefinition ifTrue: [ definitions at: each className asString put: each ] ].
	self writeLine: {
			('kind' -> 'package').
			('name' -> aString).
			('repository' -> '').
			('unloaded' -> true) }.
	definitions do: [ :each | self writeClassDefinition: each in: aString ].
	aSnapshot definitions do: [ :each |
		each isMethodDefinition ifTrue: [ self writeMethodDefinition: each in: aString slots: slots ] ]
]

{ #category : 'private' }
DsSourceCatalogue >> writeUnloadedPackagesOf: aRepository baseline: aBaselineClass [
	"What goes wrong in one package is written down, and costs the others nothing."

	| commit |
	commit := aRepository headCommit.
	(self unloadedAmong: commit packages baseline: aBaselineClass) do: [ :each |
			[ self writeSnapshot: (commit snapshotForPackage: each) named: each name asString ]
				on: Error
				do: [ :ex |
						self writeLine: {
								('kind' -> 'unread').
								('name' -> each name asString).
								('text' -> ex description asString) } ] ]
]
