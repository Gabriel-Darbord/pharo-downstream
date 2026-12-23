Class {
	#name : 'DsStackTest',
	#superclass : 'TestCase',
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'tests' }
DsStackTest >> testBlockIsNamedByItsMethod [

	| frames |
	#( 1 ) do: [ :each | frames := (DsStack on: thisContext) frames ].
	self assert: (frames first at: 'method') equals: 'DsStackTest>>testBlockIsNamedByItsMethod'
]

{ #category : 'tests' }
DsStackTest >> testFrameSaysMethodReceiverAndPackage [

	| frame |
	frame := (DsStack on: thisContext) frames first.
	self assert: (frame at: 'method') equals: 'DsStackTest>>testFrameSaysMethodReceiverAndPackage'.
	self assert: (frame at: 'receiver') equals: 'DsStackTest'.
	self assert: (frame at: 'package') equals: 'Downstream-Tests'
]

{ #category : 'tests' }
DsStackTest >> testLimit [

	self
		assert: ((DsStack on: thisContext)
				 limit: 1;
				 frames) size
		equals: 1
]

{ #category : 'tests' }
DsStackTest >> testStackEndsWhereSUnitBegins [

	(DsStack on: thisContext) frames do: [ :each | self deny: (each at: 'method') equals: 'TestCase>>runCase' ]
]
