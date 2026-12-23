Class {
	#name : 'DsCatalogueTest',
	#superclass : 'TestCase',
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'private' }
DsCatalogueTest >> entriesOf: aPackageName [

	| text |
	text := String streamContents: [ :s |
			        (DsCatalogue on: s)
				        packages: { (self class packageOrganizer packageNamed: aPackageName) };
				        write ].
	^ text lines collect: [ :each | STONJSON fromString: each ]
]

{ #category : 'tests' }
DsCatalogueTest >> testClassSaysItsParts [

	| entry |
	entry := (self entriesOf: 'SUnit-Core') detect: [ :each | (each at: 'kind') = 'class' and: [ (each at: 'name') = 'TestCase' ] ].
	self assert: (entry at: 'superclass') equals: 'TestAsserter'.
	self assert: ((entry at: 'slots') includes: 'testSelector').
	self assert: (entry at: 'package') equals: 'SUnit-Core'
]

{ #category : 'tests' }
DsCatalogueTest >> testMethodSaysItsSource [

	| entry |
	entry := (self entriesOf: 'SUnit-Core') detect: [ :each |
		         (each at: 'kind') = 'method' and: [ (each at: 'selector') = 'performTest' and: [ (each at: 'class') = 'TestCase' ] ] ].
	self assert: (entry at: 'source') equals: (TestCase >> #performTest) sourceCode withUnixLineEndings
]

{ #category : 'tests' }
DsCatalogueTest >> testOtherNameOfAClassIsAGlobal [

	| text |
	self class environment at: #DsOldNameOfSample put: DsSample.
	text := [ String streamContents: [ :s | (DsCatalogue on: s) writeGlobals ] ] ensure: [
		        self class environment removeKey: #DsOldNameOfSample ].
	self
		assert:
		(text lines collect: [ :each | STONJSON fromString: each ] thenSelect: [ :each | (each at: 'name') = 'DsOldNameOfSample' ])
			first
		equals: (Dictionary newFrom: {
					 ('kind' -> 'global').
					 ('name' -> 'DsOldNameOfSample').
					 ('class' -> 'DsSample class').
					 ('alias' -> 'DsSample') })
]

{ #category : 'tests' }
DsCatalogueTest >> testOwnPackagesAreLeftOut [

	self assertEmpty: (self entriesOf: 'Downstream-Runner')
]
