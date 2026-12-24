"
I check what is written down about a package that is not loaded.

```smalltalk
DsSourceCatalogueTest suite run
```
"
Class {
	#name : 'DsSourceCatalogueTest',
	#superclass : 'TestCase',
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'private' }
DsSourceCatalogueTest >> entries [

	| text |
	text := String streamContents: [ :s | (DsSourceCatalogue on: s) writeSnapshot: self snapshot named: 'Ds-Not-Loaded' ].
	^ text lines collect: [ :each | STONJSON fromString: each ]
]

{ #category : 'private' }
DsSourceCatalogueTest >> snapshot [

	^ MCSnapshot fromDefinitions: {
			  ((MCClassDefinition named: #DsNotLoaded)
				   superclassName: #Object;
				   instVarNames: #( 'context' );
				   yourself).
			  (MCMethodDefinition
				   className: #DsNotLoaded
				   classIsMeta: false
				   selector: #read
				   category: 'x'
				   timeStamp: ''
				   source: 'read

	^ context tempNames') }
]

{ #category : 'tests' }
DsSourceCatalogueTest >> testEachLineSaysThatItIsNotLoaded [

	self assertCollection: (self entries collect: [ :each | each at: 'kind' ]) hasSameElements: #( 'package' 'class' 'method' ).
	self entries do: [ :each | self assert: (each at: 'unloaded') ]
]

{ #category : 'tests' }
DsSourceCatalogueTest >> testInstanceVariableOfAClassThatIsNotLoadedHasItsName [

	| method use |
	method := self entries detect: [ :each | (each at: 'kind') = 'method' ].
	use := (method at: 'uses') detect: [ :each | (each at: 'use') = 'send' ].
	self assert: (use at: 'selector') equals: 'tempNames'.
	self assert: (use at: 'line') equals: 3.
	self assert: ((method at: 'receivers') at: (use at: 'receiver') + 1) equals: #( 'variable' 'context' #( 'tempNames' ) )
]

{ #category : 'tests' }
DsSourceCatalogueTest >> testNamesOfTraits [

	self
		assertCollection: ((DsSourceCatalogue on: String new writeStream) traitsIn: 'TFoo + (TBar - {#baz})')
		hasSameElements: #( 'TFoo' 'TBar' )
]

{ #category : 'tests' }
DsSourceCatalogueTest >> testNamesThatTheBaselineGivesToThisVersionAreNoOthers [

	| names |
	names := (DsSourceCatalogue on: String new writeStream) namesForOtherVersionsIn:
		         (self class environment classNamed: 'BaselineOfDownstream').
	self deny: (names includes: 'Downstream-Runner')
]

{ #category : 'tests' }
DsSourceCatalogueTest >> testPackagesForAnotherImageAreLeftOut [

	| catalogue |
	catalogue := DsSourceCatalogue on: String new writeStream.
	#( 'BaselineOfFoo' 'Foo-Pharo12' 'Foo-GemStone-Core' 'Foo-squeak' ) do: [ :each |
		self assert: (catalogue isForAnotherImage: each) ].
	#( 'Foo' 'Foo-Pharo' 'Foo-Tools2' ) do: [ :each | self deny: (catalogue isForAnotherImage: each) ]
]
